"""
multi_commander_router.py
Multi-Commander Router - 複数Commanderの合議制ルーティング

複数のCommanderに同じリクエストを送り、残差スコアベースで最適案を選択
"""
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import httpx
import asyncio

from .zero_token_types import ZeroTokenRequest, ZeroTokenRouteResult

logger = logging.getLogger("multi_commander")
# Commanderのロガーも使用（確実にログファイルに出力されるように）
commander_logger = logging.getLogger("Commander")

# 設定ファイルのパス
CONFIG_PATH = Path(__file__).parent / "config" / "multi_commander.json"


@dataclass
class CommanderConfig:
    """Commander設定"""
    name: str
    base_url: str
    enabled: bool = True
    profile: Optional[str] = None
    personality: Optional[str] = None  # 人格タイプ（stability, research, exploration, aggressive, speed）


@dataclass
class CommanderProposal:
    """Commanderからの提案"""
    commander: str
    route_result: ZeroTokenRouteResult
    residual_score: float
    meta: Dict[str, Any]


def load_commander_configs() -> List[CommanderConfig]:
    """
    Commander設定を読み込む
    
    Returns
    -------
    List[CommanderConfig]
        Commander設定のリスト
    """
    logger.info(f"[MultiCommander] Loading config from: {CONFIG_PATH}")
    if not CONFIG_PATH.exists():
        logger.warning(f"[MultiCommander] Config file not found: {CONFIG_PATH}, using default")
        # デフォルト設定（既存のCommanderをAとして使用）
        return [
            CommanderConfig(
                name="A",
                base_url="http://127.0.0.1:8200",
                enabled=True,
                profile="conservative"
            )
        ]
    
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        configs = [
            CommanderConfig(
                name=c["name"],
                base_url=c["base_url"],
                enabled=c.get("enabled", True),
                profile=c.get("profile"),
                personality=c.get("personality") or c.get("profile")  # profileをpersonalityとしても使用可能
            )
            for c in data.get("commanders", [])
        ]
        logger.info(f"[MultiCommander] Loaded {len(configs)} commander configs")
        return configs
    except Exception as e:
        logger.error(f"[MultiCommander] Failed to load config: {e}", exc_info=True)
        return []


class CommanderClient:
    """個別Commanderへのクライアント"""
    
    def __init__(self, config: CommanderConfig):
        self.config = config
    
    async def route_zero_token(
        self, 
        req: ZeroTokenRequest,
        timeout: float = 15.0
    ) -> Optional[CommanderProposal]:
        """
        Commanderにルーティングリクエストを送信
        
        Parameters
        ----------
        req : ZeroTokenRequest
            ゼロトークンリクエスト
        timeout : float
            タイムアウト(秒)
        
        Returns
        -------
        Optional[CommanderProposal]
            Commanderからの提案（失敗時はNone）
        """
        if not self.config.enabled:
            return None
        
        url = f"{self.config.base_url}/zero_token/route"
        
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                # Pydantic v2 互換性: model_dump() を優先
                request_dict = req.model_dump() if hasattr(req, 'model_dump') else req.dict()
                
                resp = await client.post(
                    url,
                    json=request_dict,
                    params={
                        "use_integration": False,  # マルチCommanderでは統合は個別に処理
                    }
                )
                resp.raise_for_status()
                payload = resp.json()
                
                # レスポンスから route_result を取得
                # commander.py の /zero_token/route は {"status": "ok", "response": ..., "route": ...} を返す
                if isinstance(payload, dict):
                    if "route" in payload:
                        route_data = payload["route"]
                    elif "response" in payload:
                        # フォールバック: response から route を構築
                        route_data = payload.get("response", {})
                    else:
                        route_data = payload
                else:
                    route_data = payload
                
                route_result = ZeroTokenRouteResult(**route_data)
                
                # 残差スコアを取得
                residual = route_result.residual_score
                if residual is None:
                    # 古いCommanderでも動くように、デフォルト値
                    residual = 1.0
                
                return CommanderProposal(
                    commander=self.config.name,
                    route_result=route_result,
                    residual_score=residual,
                    meta={
                        "base_url": self.config.base_url,
                        "profile": self.config.profile,
                    }
                )
        
        except httpx.TimeoutException:
            logger.warning(f"[MultiCommander] Commander {self.config.name} timeout")
            return None
        except httpx.HTTPStatusError as e:
            logger.warning(f"[MultiCommander] Commander {self.config.name} HTTP error: {e.response.status_code}")
            return None
        except Exception as e:
            logger.warning(f"[MultiCommander] Commander {self.config.name} failed: {e}")
            return None


class MultiCommanderRouter:
    """複数Commanderの合議制ルーター"""
    
    def __init__(self, configs: Optional[List[CommanderConfig]] = None):
        """
        Parameters
        ----------
        configs : Optional[List[CommanderConfig]]
            Commander設定リスト（Noneの場合は設定ファイルから読み込み）
        """
        self.configs = configs or load_commander_configs()
        self.clients = [CommanderClient(c) for c in self.configs if c.enabled]
        
        # 人格投票エンジンを初期化
        try:
            from .commander_personality import PersonalityVotingEngine, CommanderPersonality
            self.personality_voting = PersonalityVotingEngine()
            self.personality_enum = CommanderPersonality
        except ImportError:
            logger.warning("[MultiCommander] PersonalityVotingEngine not available")
            self.personality_voting = None
            self.personality_enum = None
        
        logger.info(
            f"[MultiCommander] Initialized with {len(self.clients)} commanders: "
            f"{[c.config.name for c in self.clients]}"
        )
    
    async def route(
        self, 
        req: ZeroTokenRequest,
        timeout: float = 15.0
    ) -> Tuple[ZeroTokenRouteResult, str, Dict[str, Dict[str, float]]]:
        """
        複数Commanderにリクエストを送り、最適案を選択
        
        Parameters
        ----------
        req : ZeroTokenRequest
            ゼロトークンリクエスト
        timeout : float
            タイムアウト(秒)
        
        Returns
        -------
        ZeroTokenRouteResult
            最適なルーティング結果
        
        Raises
        ------
        RuntimeError
            どのCommanderも応答しなかった場合
        """
        # 確実にログを出力（複数の方法で）
        try:
            # ファイルに直接書き込み（確実に記録される）
            from pathlib import Path
            debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
            debug_log.parent.mkdir(parents=True, exist_ok=True)
            with open(debug_log, "a", encoding="utf-8") as f:
                f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] route() ENTERED: op={req.op}, intent={req.intent}\n")
            
            commander_logger.info(f"[MultiCommander] route() ENTERED: op={req.op}, intent={req.intent}")
            logger.info(f"[MultiCommander] route() ENTERED: op={req.op}, intent={req.intent}")
            # 標準エラー出力にも出力（uvicornが確実に拾う）
            import sys
            print(f"[MultiCommander] route() ENTERED: op={req.op}, intent={req.intent}", file=sys.stderr, flush=True)
            print(f"[MultiCommander] route() ENTERED: op={req.op}, intent={req.intent}", flush=True)
        except Exception as log_err:
            # ログ出力自体が失敗した場合でも記録
            try:
                commander_logger.error(f"[MultiCommander] Failed to log route() entry: {log_err}", exc_info=True)
            except:
                pass
        
        proposals: List[CommanderProposal] = []
        
        # 全Commanderに並列でリクエストを送信
        tasks = [
            client.route_zero_token(req, timeout=timeout)
            for client in self.clients
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, Exception):
                logger.warning(f"[MultiCommander] Commander request exception: {result}")
                continue
            if result is not None:
                proposals.append(result)
        
        # デバッグログ：proposalsの内容を確認
        logger.info(f"[DEBUG-PROPOSAL] Total proposals received: {len(proposals)}")
        for i, proposal in enumerate(proposals):
            logger.info(f"[DEBUG-PROPOSAL] Proposal {i}: commander={proposal.commander if hasattr(proposal, 'commander') else 'N/A'}, "
                       f"residual={proposal.residual_score if hasattr(proposal, 'residual_score') else 'N/A'}, "
                       f"route_result={proposal.route_result.action if hasattr(proposal, 'route_result') and hasattr(proposal.route_result, 'action') else 'N/A'}, "
                       f"target_mini={proposal.route_result.target_mini if hasattr(proposal, 'route_result') and hasattr(proposal.route_result, 'target_mini') else 'N/A'}")
        
        if not proposals:
            # どこも応答しない場合のフォールバック
            logger.error("[MultiCommander] No commander responded")
            raise RuntimeError("No commander responded")
        
        # 投票ロジック（拡張版）：人格投票 + 残差・成功率・ELOを考慮
        # ★重要：人格投票ON/OFFに関わらず、まず全Commanderのbase weightを計算してscored_proposalsを作成
        # scored_proposalsを関数スコープで初期化（weight変数を完全廃止）
        scored_proposals = []
        best = None
        winner = None
        
        try:
            from .commander_stats import get_stats_manager
            stats_manager = get_stats_manager()
            
            # 人格投票が利用可能かチェック（winner決定に使用）
            use_personality_voting = (
                self.personality_voting is not None and
                self.personality_enum is not None and
                any(c.personality for c in self.configs if c.enabled)
            )
            
            # デバッグログファイルに記録
            debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
            with open(debug_log, "a", encoding="utf-8") as f:
                f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] Personality voting available: {use_personality_voting}, "
                       f"personality_voting={self.personality_voting is not None}, "
                       f"personality_enum={self.personality_enum is not None}, "
                       f"enabled_with_personality={sum(1 for c in self.configs if c.enabled and c.personality)}\n")
            
            logger.info(
                f"[MultiCommander] Personality voting available: {use_personality_voting}, "
                f"personality_voting={self.personality_voting is not None}, "
                f"personality_enum={self.personality_enum is not None}, "
                f"enabled_with_personality={sum(1 for c in self.configs if c.enabled and c.personality)}"
            )
            
            if use_personality_voting:
                # 人格別投票を実行
                personalities = []
                proposal_dicts = []
                stats_map = {}
                
                # デバッグログファイルに記録
                debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
                with open(debug_log, "a", encoding="utf-8") as f:
                    f.write(f"[{__import__('datetime').datetime.now()}] [VOTING] Starting personality voting for {len(proposals)} proposals\n")
                    f.write(f"[{__import__('datetime').datetime.now()}] [VOTING] Available commanders: {[c.name for c in self.configs if c.enabled]}\n")
                    f.write(f"[{__import__('datetime').datetime.now()}] [VOTING] Commander personalities: {[(c.name, c.personality) for c in self.configs if c.enabled]}\n")
                
                logger.info(f"[VOTING] Starting personality voting for {len(proposals)} proposals")
                logger.info(f"[VOTING] Available commanders: {[c.name for c in self.configs if c.enabled]}")
                logger.info(f"[VOTING] Commander personalities: {[(c.name, c.personality) for c in self.configs if c.enabled]}")
                
                for proposal in proposals:
                    # Commander名から設定を取得
                    commander_config = next(
                        (c for c in self.configs if c.name == proposal.commander),
                        None
                    )
                    
                    # デバッグログファイルに記録
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{__import__('datetime').datetime.now()}] [VOTING] Processing proposal from commander={proposal.commander}, "
                               f"config_found={commander_config is not None}, "
                               f"config_personality={commander_config.personality if commander_config else 'None'}\n")
                    
                    if commander_config and commander_config.personality:
                        try:
                            # 小文字に変換してからEnumに変換
                            personality_str = commander_config.personality.lower()
                            personality = self.personality_enum(personality_str)
                            with open(debug_log, "a", encoding="utf-8") as f:
                                f.write(f"[{__import__('datetime').datetime.now()}] [VOTING] Commander {proposal.commander}: personality_str={personality_str}, personality_enum={personality}\n")
                        except ValueError:
                            logger.warning(f"[MultiCommander] Invalid personality: {commander_config.personality}, using STABILITY")
                            personality = self.personality_enum.STABILITY
                            with open(debug_log, "a", encoding="utf-8") as f:
                                f.write(f"[{__import__('datetime').datetime.now()}] [VOTING] Commander {proposal.commander}: Invalid personality, using STABILITY\n")
                    else:
                        # デフォルトは安定型
                        personality = self.personality_enum.STABILITY
                        with open(debug_log, "a", encoding="utf-8") as f:
                            f.write(f"[{__import__('datetime').datetime.now()}] [VOTING] Commander {proposal.commander}: No personality config, using STABILITY\n")
                    
                    personalities.append(personality)
                    
                    # 提案を辞書形式に変換
                    proposal_dict = {
                        "commander": proposal.commander,
                        "residual_score": proposal.residual_score,
                        "confidence": proposal.route_result.confidence if hasattr(proposal.route_result, 'confidence') else 0.5,
                        "route": proposal.route_result.route if hasattr(proposal.route_result, 'route') else [],
                        "target_mini": proposal.route_result.target_mini if hasattr(proposal.route_result, 'target_mini') else None,
                        "latency_ms": proposal.meta.get("latency_ms", 1000.0),
                    }
                    proposal_dicts.append(proposal_dict)
                    
                    # 統計情報を取得
                    stats_map[proposal.commander] = {
                        "success_rate": stats_manager.get_success_rate(proposal.commander),
                        "elo": stats_manager.get_elo(proposal.commander),
                    }
                
                # 逆再生ログデータを取得（研究者型用）
                backward_replay_data = None
                try:
                    # デバッグログファイルに記録
                    debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] [DEBUG] Attempting to load backward replay data...\n")
                    
                    commander_logger.info("[MultiCommander] [DEBUG] Attempting to load backward replay data...")
                    logger.info("[MultiCommander] [DEBUG] Attempting to load backward replay data...")
                    print("[MultiCommander] [DEBUG] Attempting to load backward replay data...", flush=True)
                    from .backward_replay import get_replay_analyzer
                    
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] [DEBUG] get_replay_analyzer imported successfully\n")
                    
                    commander_logger.info("[MultiCommander] [DEBUG] get_replay_analyzer imported successfully")
                    logger.info("[MultiCommander] [DEBUG] get_replay_analyzer imported successfully")
                    print("[MultiCommander] [DEBUG] get_replay_analyzer imported successfully", flush=True)
                    
                    analyzer = get_replay_analyzer()
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] [DEBUG] analyzer created: {analyzer}\n")
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] [DEBUG] analyzer.log_file = {analyzer.log_file}\n")
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] [DEBUG] log_file.exists() = {analyzer.log_file.exists() if analyzer.log_file else 'N/A'}\n")
                    
                    commander_logger.info(f"[MultiCommander] [DEBUG] analyzer created: {analyzer}")
                    commander_logger.info(f"[MultiCommander] [DEBUG] analyzer.log_file = {analyzer.log_file}")
                    commander_logger.info(f"[MultiCommander] [DEBUG] log_file.exists() = {analyzer.log_file.exists() if analyzer.log_file else 'N/A'}")
                    logger.info(f"[MultiCommander] [DEBUG] analyzer created: {analyzer}")
                    logger.info(f"[MultiCommander] [DEBUG] analyzer.log_file = {analyzer.log_file}")
                    logger.info(f"[MultiCommander] [DEBUG] log_file.exists() = {analyzer.log_file.exists() if analyzer.log_file else 'N/A'}")
                    print(f"[MultiCommander] [DEBUG] analyzer created: {analyzer}", flush=True)
                    print(f"[MultiCommander] [DEBUG] analyzer.log_file = {analyzer.log_file}", flush=True)
                    print(f"[MultiCommander] [DEBUG] log_file.exists() = {analyzer.log_file.exists() if analyzer.log_file else 'N/A'}", flush=True)
                    
                    # 最近のタスクを逆再生分析（最大10件）
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] [DEBUG] Calling analyze_recent_tasks(limit=10)...\n")
                    
                    commander_logger.info("[MultiCommander] [DEBUG] Calling analyze_recent_tasks(limit=10)...")
                    logger.info("[MultiCommander] [DEBUG] Calling analyze_recent_tasks(limit=10)...")
                    print("[MultiCommander] [DEBUG] Calling analyze_recent_tasks(limit=10)...", flush=True)
                    recent_analyses = analyzer.analyze_recent_tasks(limit=10)
                    
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] [DEBUG] analyze_recent_tasks returned: {len(recent_analyses)} analyses\n")
                    
                    commander_logger.info(f"[MultiCommander] [DEBUG] analyze_recent_tasks returned: {len(recent_analyses)} analyses")
                    logger.info(f"[MultiCommander] [DEBUG] analyze_recent_tasks returned: {len(recent_analyses)} analyses")
                    print(f"[MultiCommander] [DEBUG] analyze_recent_tasks returned: {len(recent_analyses)} analyses", flush=True)
                    
                    if recent_analyses:
                        logger.info(f"[MultiCommander] [DEBUG] First analysis: {recent_analyses[0] if recent_analyses else 'N/A'}")
                    else:
                        logger.warning("[MultiCommander] [DEBUG] analyze_recent_tasks returned empty list")
                    
                    # 問題のあるMiniを抽出
                    anomaly_minis = set()
                    spike_minis = set()
                    divergence_minis = set()
                    bad_pattern_minis = set()
                    
                    for analysis in recent_analyses:
                        # 異常点からMiniを抽出
                        for anomaly in analysis.anomaly_points:
                            mini_name = anomaly.get("mini_name")
                            if mini_name:
                                anomaly_minis.add(mini_name)
                        
                        # 残差スパイクからMiniを抽出
                        for spike in analysis.residual_spikes:
                            mini_name = spike.get("mini_name")
                            if mini_name:
                                spike_minis.add(mini_name)
                        
                        # 判断分岐からMiniを抽出（分岐が発生したMiniは注意が必要）
                        for divergence in analysis.decision_divergence:
                            minis = divergence.get("minis", [])
                            for mini_name in minis:
                                divergence_minis.add(mini_name)
                    
                    # BADPatternを検出（experience_log.jsonlから直接抽出）
                    try:
                        # ログファイルから直接BADPatternを検出
                        if analyzer.log_file.exists():
                            with open(analyzer.log_file, "r", encoding="utf-8") as f:
                                for line in f:
                                    if not line.strip():
                                        continue
                                    try:
                                        entry = json.loads(line)
                                        # final_decision_quality = "bad" のエントリを検出
                                        if entry.get("final_decision_quality") == "bad":
                                            # per_miniからMini名を抽出
                                            per_mini = entry.get("per_mini", [])
                                            for mini_result in per_mini:
                                                mini_name = mini_result.get("name")
                                                if mini_name:
                                                    bad_pattern_minis.add(mini_name)
                                    except json.JSONDecodeError:
                                        continue
                    except Exception as e:
                        logger.debug(f"[MultiCommander] BADPattern detection failed: {e}")
                    
                    backward_replay_data = {
                        "anomaly_minis": list(anomaly_minis),
                        "spike_minis": list(spike_minis),
                        "divergence_minis": list(divergence_minis),
                        "bad_pattern_minis": list(bad_pattern_minis),
                        "total_analyses": len(recent_analyses),
                    }
                    
                    logger.info(
                        f"[MultiCommander] Backward replay data loaded: "
                        f"anomaly_minis={len(backward_replay_data['anomaly_minis'])}, "
                        f"spike_minis={len(backward_replay_data['spike_minis'])}, "
                        f"divergence_minis={len(backward_replay_data['divergence_minis'])}, "
                        f"bad_pattern_minis={len(backward_replay_data['bad_pattern_minis'])}, "
                        f"total_analyses={backward_replay_data['total_analyses']}"
                    )
                    if backward_replay_data["anomaly_minis"] or backward_replay_data["spike_minis"] or backward_replay_data["bad_pattern_minis"]:
                        logger.info(
                            f"[MultiCommander] Problematic minis detected: "
                            f"anomaly={backward_replay_data['anomaly_minis']}, "
                            f"spike={backward_replay_data['spike_minis']}, "
                            f"bad_pattern={backward_replay_data['bad_pattern_minis']}"
                        )
                except ImportError as e:
                    commander_logger.error(f"[MultiCommander] [ERROR] ImportError: {e}", exc_info=True)
                    logger.error(f"[MultiCommander] [ERROR] ImportError: {e}", exc_info=True)
                    print(f"[MultiCommander] [ERROR] ImportError: {e}", flush=True)
                    backward_replay_data = None
                except Exception as e:
                    import traceback
                    commander_logger.error(f"[MultiCommander] [ERROR] Exception in backward replay loading: {e}", exc_info=True)
                    commander_logger.error(f"[MultiCommander] [ERROR] Traceback: {traceback.format_exc()}")
                    logger.error(f"[MultiCommander] [ERROR] Exception in backward replay loading: {e}", exc_info=True)
                    logger.error(f"[MultiCommander] [ERROR] Traceback: {traceback.format_exc()}")
                    print(f"[MultiCommander] [ERROR] Exception in backward replay loading: {e}", flush=True)
                    backward_replay_data = None
                
                # backward_replay_dataがNoneの場合のログ
                debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
                if backward_replay_data is None:
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] [WARNING] backward_replay_data is None - Research Commander will not apply penalties\n")
                    commander_logger.warning("[MultiCommander] [WARNING] backward_replay_data is None - Research Commander will not apply penalties")
                    logger.warning("[MultiCommander] [WARNING] backward_replay_data is None - Research Commander will not apply penalties")
                    print("[MultiCommander] [WARNING] backward_replay_data is None - Research Commander will not apply penalties", flush=True)
                else:
                    anomaly_count = len(backward_replay_data.get('anomaly_minis', []))
                    spike_count = len(backward_replay_data.get('spike_minis', []))
                    bad_pattern_count = len(backward_replay_data.get('bad_pattern_minis', []))
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{__import__('datetime').datetime.now()}] [MultiCommander] backward_replay_data loaded: anomaly={anomaly_count}, spike={spike_count}, bad_pattern={bad_pattern_count}\n")
                    commander_logger.info(
                        f"[MultiCommander] backward_replay_data loaded: "
                        f"anomaly={anomaly_count}, "
                        f"spike={spike_count}, "
                        f"bad_pattern={bad_pattern_count}"
                    )
                    logger.info(
                        f"[MultiCommander] backward_replay_data loaded: "
                        f"anomaly={anomaly_count}, "
                        f"spike={spike_count}, "
                        f"bad_pattern={bad_pattern_count}"
                    )
                    print(f"[MultiCommander] backward_replay_data loaded: anomaly={anomaly_count}, spike={spike_count}, bad_pattern={bad_pattern_count}", flush=True)
                
                # 人格投票を実行
                vote_result = self.personality_voting.vote(
                    proposal_dicts,
                    personalities,
                    stats_map,
                    backward_replay_data
                )
                
                # 投票結果から最適な提案を選択
                winner_name = vote_result["winner"]
                best = next(p for p in proposals if p.commander == winner_name)
                winner = winner_name
                # best_weight変数は廃止（scored_proposals経由で参照）
                
                # 投票詳細をmetaに追加
                for proposal in proposals:
                    if proposal.commander in vote_result["details"]:
                        detail = vote_result["details"][proposal.commander]
                        proposal.meta.update({
                            "personality": detail["personality"],
                            "personality_weight": detail["personality_weight"],
                            "vote_weight": detail["vote_weight"],
                            "final_score": detail["final_score"],
                            "voting_method": "personality",
                            "final_weight": detail["final_score"],  # final_weightも設定
                        })
                
                # 詳細な投票ログを出力
                logger.info(
                    f"[MultiCommander] Personality voting selected Commander {winner_name} "
                    f"(personality={vote_result['details'][winner_name]['personality']}, "
                    f"final_score={vote_result['details'][winner_name]['final_score']:.3f})"
                )
                # 投票詳細をログ出力
                vote_details_str = ', '.join([
                    f"{name}: {detail['personality']}={detail['final_score']:.3f}"
                    for name, detail in vote_result['details'].items()
                ])
                logger.info(f"[MultiCommander] Voting details: {vote_details_str}")
            
            # 人格投票が使用された場合でも、scored_proposalsを作成（candidates_stats構築用）
            # パターンマッチの重みを計算（GoodPattern/BADPattern）
            pattern_weight_map = {}
            try:
                from .pattern_registry import PatternRegistry
                pattern_registry = PatternRegistry()
                
                # GoodPatternとBADPatternを取得
                good_patterns = pattern_registry.get_good_patterns() if hasattr(pattern_registry, 'get_good_patterns') else []
                bad_patterns = pattern_registry.get_bad_patterns() if hasattr(pattern_registry, 'get_bad_patterns') else []
                
                # 現在のリクエストからstep_sequenceを構築
                current_op = req.op
                current_route = []
                if hasattr(req, 'route') and req.route:
                    current_route = [r.replace("Mini", "").lower() for r in req.route if isinstance(r, str)]
                current_step_sequence = [current_op] + current_route if current_op else current_route
                
                logger.debug(f"[MultiCommander] Current step_sequence: {current_step_sequence}")
                logger.debug(f"[MultiCommander] GoodPatterns available: {len(good_patterns)}, BADPatterns: {len(bad_patterns)}")
                
                # 各提案のルートがパターンに一致するかチェック
                for proposal in proposals:
                    route_action = proposal.route_result.action
                    target_mini = proposal.route_result.target_mini if hasattr(proposal.route_result, 'target_mini') else None
                    
                    # 提案のstep_sequenceを構築
                    proposal_step_sequence = [current_op] if current_op else []
                    if target_mini:
                        proposal_step_sequence.append(target_mini.replace("Mini", "").lower())
                    
                    pattern_weight = 1.0
                    matched_good_pattern = None
                    matched_bad_pattern = None
                    
                    # GoodPatternに一致する場合は重みを上げる（step_sequence全体をチェック）
                    for good_pattern in good_patterns:
                        pattern_seq = good_pattern.get("step_sequence", [])
                        if not pattern_seq:
                            continue
                        
                        # [success] suffixを除去して比較
                        pattern_seq_clean = [s for s in pattern_seq if s != "[success]"]
                        
                        # step_sequenceが一致するかチェック（部分一致も許可）
                        if len(pattern_seq_clean) > 0:
                            # 完全一致または部分一致
                            if pattern_seq_clean == proposal_step_sequence[:len(pattern_seq_clean)]:
                                success_rate = good_pattern.get("success_rate", 0.5)
                                # success_rateに応じて重みを調整（0.5以上で1.5倍、0.7以上で2.0倍）
                                if success_rate >= 0.7:
                                    pattern_weight *= 2.0
                                elif success_rate >= 0.5:
                                    pattern_weight *= 1.5
                                else:
                                    pattern_weight *= 1.3
                                
                                matched_good_pattern = pattern_seq
                                logger.info(
                                    f"[MultiCommander] Commander {proposal.commander} matched GoodPattern: "
                                    f"{pattern_seq_clean} (success_rate={success_rate:.3f}, weight_multiplier={pattern_weight:.2f})"
                                )
                                break
                    
                    # BADPatternに一致する場合は重みを下げる
                    for bad_pattern in bad_patterns:
                        pattern_seq = bad_pattern.get("step_sequence", [])
                        if not pattern_seq:
                            continue
                        
                        # step_sequenceが一致するかチェック
                        if len(pattern_seq) > 0:
                            if pattern_seq == proposal_step_sequence[:len(pattern_seq)]:
                                pattern_weight *= 0.5  # BADPatternは大幅に重みを下げる
                                matched_bad_pattern = pattern_seq
                                logger.info(
                                    f"[MultiCommander] Commander {proposal.commander} matched BADPattern: "
                                    f"{pattern_seq} (weight_multiplier={pattern_weight:.2f})"
                                )
                                break
                    
                    pattern_weight_map[proposal.commander] = pattern_weight
                    
                    if matched_good_pattern:
                        proposal.meta["matched_good_pattern"] = matched_good_pattern
                        proposal.meta["pattern_weight"] = pattern_weight
                    elif matched_bad_pattern:
                        proposal.meta["matched_bad_pattern"] = matched_bad_pattern
                        proposal.meta["pattern_weight"] = pattern_weight
                    
            except ImportError:
                logger.debug("[MultiCommander] PatternRegistry not available, skipping pattern matching")
            except Exception as e:
                logger.warning(f"[MultiCommander] Pattern matching failed: {e}")
                import traceback
                logger.debug(f"[MultiCommander] Pattern matching traceback: {traceback.format_exc()}")
            
            # 各提案の重みを計算（weight変数を廃止し、scored_proposals経由に統一）
            scored_proposals = []
            
            for proposal in proposals:
                if proposal is None:
                    logger.warning(f"[MultiCommander] Skipping None proposal")
                    continue
                
                try:
                    residual = proposal.residual_score
                    success_rate = stats_manager.get_success_rate(proposal.commander)
                    elo = stats_manager.get_elo(proposal.commander)
                    pattern_weight = pattern_weight_map.get(proposal.commander, 1.0)
                    
                    # 重み計算: (1 / residual) * success_rate * (elo / 1000) * pattern_weight
                    # 残差が小さいほど、成功率が高いほど、ELOが高いほど、GoodPattern一致で重みが大きい
                    calculated_weight = (1.0 / (1.0 + residual)) * success_rate * (elo / 1000.0) * pattern_weight
                    
                    # 統計情報をmetaに保存（比較ログ用）
                    proposal.meta.update({
                        "success_rate": success_rate,
                        "elo": elo,
                        "pattern_weight": pattern_weight,
                        "final_weight": calculated_weight,
                    })
                    
                    # scored_proposalsを辞書形式で統一（weight変数を廃止）
                    scored_proposals.append({
                        "commander": proposal.commander,
                        "proposal": proposal,
                        "weight": calculated_weight,
                        "residual": residual,
                        "success_rate": success_rate,
                        "elo": elo,
                        "pattern_weight": pattern_weight,
                    })
                    
                    logger.debug(
                        f"[MultiCommander] Commander {proposal.commander}: "
                        f"residual={residual:.3f}, success_rate={success_rate:.3f}, "
                        f"elo={elo:.1f}, pattern_weight={pattern_weight:.2f}, weight={calculated_weight:.3f}"
                    )
                except Exception as e:
                    logger.error(f"[MultiCommander] Failed to calculate weight for {proposal.commander if hasattr(proposal, 'commander') else 'unknown'}: {e}", exc_info=True)
                    continue
            
            # scored_proposalsが空の場合は早期return
            if not scored_proposals:
                logger.error("[MultiCommander] No valid proposals after scoring")
                # フォールバック：残差が最小の案を選択
                if proposals:
                    best = min(proposals, key=lambda p: p.residual_score)
                    winner = best.commander
                    # デフォルト値でcandidates_statsを作成
                    candidates_stats = {}
                    for p in proposals:
                        # 最小限の情報のみを含める（OverflowError対策）
                        candidates_stats[p.commander] = {
                            "residual": float(p.residual_score),
                            "success_rate": 0.5,
                            "elo": 1000.0,
                            "pattern_weight": 1.0,
                            "final_weight": float(1.0 / (1.0 + p.residual_score)),
                        }
                    return best.route_result, winner, candidates_stats
                else:
                    raise RuntimeError("No valid proposals available")
            
            # 人格投票が使用されていない場合のみ、従来のロジックを使用
            if not use_personality_voting:
                # 重みが最大の案を選択
                best_scored = max(scored_proposals, key=lambda p: p["weight"])
                best = best_scored["proposal"]
                winner = best_scored["commander"]
                # best_weight変数は廃止（scored_proposals経由で参照）
                
                logger.info(
                    f"[MultiCommander] Selected Commander {best.commander} "
                    f"(residual={best.residual_score:.3f}, "
                    f"success_rate={stats_manager.get_success_rate(best.commander):.3f}, "
                    f"elo={stats_manager.get_elo(best.commander):.1f}, "
                    f"weight={best_scored['weight']:.3f}, "
                    f"total_proposals={len(proposals)})"
                )
            # 人格投票の結果は既にbestとwinnerが設定されている
        except ImportError:
            # 統計マネージャーが利用できない場合は残差のみで選択
            logger.warning("[MultiCommander] CommanderStats not available, using residual-only selection")
            best = min(proposals, key=lambda p: p.residual_score)
            winner = best.commander
            
            # 統計情報がない場合のデフォルト値
            for p in proposals:
                p.meta.update({
                    "success_rate": 0.5,
                    "elo": 1000.0,
                    "pattern_weight": 1.0,
                    "final_weight": 1.0 / (1.0 + p.residual_score),
                })
            
            logger.info(
                f"[MultiCommander] Selected Commander {best.commander} "
                f"(residual={best.residual_score:.3f}, "
                f"total_proposals={len(proposals)})"
            )
        
        # 統計情報を計算
        avg_residual = sum(p.residual_score for p in proposals) / len(proposals)
        min_residual = min(p.residual_score for p in proposals)
        max_residual = max(p.residual_score for p in proposals)
        
        # 成功/失敗を記録（将来的に実際の結果で更新）
        # ここでは選択されたCommanderを「成功候補」として記録
        try:
            from .commander_stats import get_stats_manager
            stats_manager = get_stats_manager()
            
            # 選択されたCommanderの成功を記録（暫定的）
            # 実際の成功/失敗は後で評価して更新する必要がある
            stats_manager.record_success(
                best.commander,
                residual_score=best.residual_score
            )
            
            # 選択されなかったCommanderのELOも更新（対戦として扱う）
            winner_elo = stats_manager.get_elo(best.commander)
            for proposal in proposals:
                if proposal.commander != best.commander:
                    loser_elo = stats_manager.get_elo(proposal.commander)
                    rating_diff = winner_elo - loser_elo
                    residual_gap = abs(best.residual_score - proposal.residual_score)
                    final_weight_diff = best.meta.get("final_weight", 0.0) - proposal.meta.get("final_weight", 0.0)
                    
                    stats_manager.update_elo(
                        proposal.commander,
                        success=False,
                        opponent_elo=winner_elo,
                        rating_diff=rating_diff,
                        residual_gap=residual_gap,
                        final_weight_diff=-final_weight_diff  # 負け側なので符号反転
                    )
            
            # 選択されたCommanderのELOを更新（チューニング版）
            if len(proposals) > 1:
                # 他のCommanderの平均ELOを対戦相手として使用
                opponent_elos = [
                    stats_manager.get_elo(p.commander)
                    for p in proposals
                    if p.commander != best.commander
                ]
                if opponent_elos:
                    avg_opponent_elo = sum(opponent_elos) / len(opponent_elos)
                    rating_diff = winner_elo - avg_opponent_elo
                    
                    # 残差の差を計算
                    other_residuals = [p.residual_score for p in proposals if p.commander != best.commander]
                    if other_residuals:
                        avg_other_residual = sum(other_residuals) / len(other_residuals)
                        residual_gap = abs(best.residual_score - avg_other_residual)
                    else:
                        residual_gap = None
                    
                    # final_weightの差を計算
                    other_weights = [p.meta.get("final_weight", 0.0) for p in proposals if p.commander != best.commander]
                    if other_weights:
                        avg_other_weight = sum(other_weights) / len(other_weights)
                        final_weight_diff = best.meta.get("final_weight", 0.0) - avg_other_weight
                    else:
                        final_weight_diff = None
                    
                    # 期待された勝者を推定（残差が小さい方）
                    expected_winner = min(proposals, key=lambda p: p.residual_score).commander
                    actual_winner = best.commander
                    
                    stats_manager.update_elo(
                        best.commander,
                        success=True,
                        opponent_elo=avg_opponent_elo,
                        rating_diff=rating_diff,
                        residual_gap=residual_gap,
                        final_weight_diff=final_weight_diff,
                        expected_winner=expected_winner,
                        actual_winner=actual_winner
                    )
        except ImportError:
            pass  # 統計マネージャーが利用できない場合はスキップ
        
        # --- 比較ログの可視化：候補Commanderの詳細をまとめる ---
        # ★重要：candidates_statsは必ずscored_proposals経由で構築（weight変数を完全廃止）
        candidates_stats = {}
        
        # scored_proposalsが空の場合はproposalsから構築（フォールバック）
        if not scored_proposals:
            # フォールバック：proposalsから直接構築
            for p in proposals:
                # 最小限の情報のみを含める（OverflowError対策）
                stats = {
                    "residual": float(p.residual_score),
                    "success_rate": float(p.meta.get("success_rate", 0.5)),
                    "elo": float(p.meta.get("elo", 1000.0)),
                    "pattern_weight": float(p.meta.get("pattern_weight", 1.0)),
                    "final_weight": float(p.meta.get("final_weight", 0.0)),
                }
                # 人格情報のみ追加（重いデータは除外）
                if "personality" in p.meta:
                    stats["personality"] = str(p.meta["personality"])
                else:
                    # 人格情報がない場合、設定から取得を試みる
                    commander_config = next(
                        (c for c in self.configs if c.name == p.commander),
                        None
                    )
                    if commander_config and commander_config.personality:
                        stats["personality"] = str(commander_config.personality)
                candidates_stats[p.commander] = stats
        else:
            # 通常：scored_proposalsから構築（weight変数を完全廃止）
            for scored in scored_proposals:
                commander_name = scored["commander"]
                proposal = scored["proposal"]
                
                # 最小限の情報のみを含める（OverflowError対策）
                stats = {
                    "residual": float(scored["residual"]),
                    "success_rate": float(scored["success_rate"]),
                    "elo": float(scored["elo"]),
                    "pattern_weight": float(scored["pattern_weight"]),
                    "final_weight": float(scored["weight"]),
                }
                
                # 人格情報のみ追加（重いデータは除外）
                if "personality" in proposal.meta:
                    stats["personality"] = str(proposal.meta["personality"])
                else:
                    # 人格情報がない場合、設定から取得を試みる
                    commander_config = next(
                        (c for c in self.configs if c.name == commander_name),
                        None
                    )
                    if commander_config and commander_config.personality:
                        stats["personality"] = str(commander_config.personality)
                
                candidates_stats[commander_name] = stats
        
        # route_result にメタ情報を追加
        # ZeroTokenRouteResult には data フィールドがないので、reason に追加情報を付与するか、
        # commander.py 側でレスポンスに含める
        # ここでは route_result を返し、commander.py 側で candidates_stats を追加する
        
        # ★デバッグログ：このコードが使われているか確認
        logger.info("### USING REDUCED candidates_stats (OverflowError fix applied) ###")
        logger.debug(f"[MultiCommander] Returning route_result with candidates_stats size: {len(candidates_stats)} commanders")
        
        return best.route_result, winner, candidates_stats

