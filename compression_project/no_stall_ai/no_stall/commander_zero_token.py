"""
commander_zero_token.py
Zero-Token Communication Router for Commander

記号ベース通信のルーティングエンジン
"""
from __future__ import annotations

import logging
import time
from typing import Dict, Any, Optional, List, Tuple
import requests
import concurrent.futures
from collections import Counter

from .zero_token_types import (
    ZeroTokenRequest,
    ZeroTokenResponse,
    ZeroTokenRouteResult,
)

logger = logging.getLogger("commander_zero_token")

# ExperienceCurveの遅延インポート
_experience_curve = None
_experience_logger = None

def _get_experience_curve():
    """ExperienceCurveCoreインスタンスを取得（シングルトン）"""
    global _experience_curve
    if _experience_curve is None:
        try:
            from ..experience_curve.experience_curve_core import ExperienceCurveCore
            from ..experience_curve.experience_logger import ExperienceLogger
            global _experience_logger
            _experience_logger = ExperienceLogger()
            _experience_curve = ExperienceCurveCore(logger=_experience_logger)
            # 既存ログから経験を読み込み
            update_result = _experience_curve.update_from_logs(limit=1000)
            logger.info(
                f"[ZeroTokenRouter] ExperienceCurve initialized: "
                f"minis={update_result.get('updated_minis', 0)}, "
                f"synergies={update_result.get('updated_synergies', 0)}, "
                f"strategies={update_result.get('updated_strategies', 0)}"
            )
        except ImportError:
            logger.debug("[ZeroTokenRouter] ExperienceCurve not available")
    return _experience_curve

def _get_experience_logger():
    """ExperienceLoggerインスタンスを取得（シングルトン）"""
    global _experience_logger
    if _experience_logger is None:
        try:
            # 相対インポートと絶対インポートの両方を試す
            try:
                from ..experience_curve.experience_logger import ExperienceLogger
            except ImportError:
                from no_stall.experience_curve.experience_logger import ExperienceLogger
            _experience_logger = ExperienceLogger()
            logger.info(f"[ZeroTokenRouter] ExperienceLogger initialized: {_experience_logger.log_file}")
        except ImportError as e:
            logger.warning(f"[ZeroTokenRouter] ExperienceLogger import failed: {e}")
        except Exception as e:
            logger.error(f"[ZeroTokenRouter] ExperienceLogger initialization failed: {e}")
            import traceback
            logger.error(traceback.format_exc())
    return _experience_logger


class ZeroTokenRouter:
    """
    Zero-Token Communication Router
    
    Commander が記号ベースで Mini 間をルーティングするエンジン
    """
    
    def __init__(
        self,
        mini_configs: Optional[Dict[str, Dict[str, Any]]] = None,
        use_pattern_registry: bool = True,
    ):
        """
        Parameters
        ----------
        mini_configs : Optional[Dict[str, Dict[str, Any]]]
            Mini 設定辞書
            {
                "clarify": {"port": 8301, "url": "http://127.0.0.1:8301"},
                "fix": {"port": 8302, "url": "http://127.0.0.1:8302"},
                ...
            }
        use_pattern_registry : bool
            Pattern Registry を使用するか(デフォルト: True)
        """
        self.mini_configs = mini_configs or {}
        self.use_pattern_registry = use_pattern_registry
        
        # 操作タイプ → Mini 名のマッピング
        self.op_to_mini: Dict[str, str] = {
            "clarify": "clarify",
            "fix": "fix",
            "check": "check",
            "generate": "generate",
            "execute": "execute",
            "analyze": "clarify",  # analyze は clarify にマッピング(GitHub最適化など)
        }
        
        # Pattern Registry の初期化(遅延インポート)
        self._pattern_registry = None
        if self.use_pattern_registry:
            try:
                from .pattern_registry import PatternRegistry
                self._pattern_registry = PatternRegistry()
                logger.info("[ZeroTokenRouter] Pattern Registry enabled")
            except ImportError:
                logger.warning("[ZeroTokenRouter] Pattern Registry not available")
                self.use_pattern_registry = False
        
        # Mini Scorer の初期化(Toolformer-style)
        self._mini_scorer = None
        self._routing_profile = "conservative"  # デフォルトは安定志向
        try:
            from .mini_scorer import MiniScorer
            self._mini_scorer = MiniScorer(preset=self._routing_profile)
            logger.info(f"[ZeroTokenRouter] Mini Scorer enabled (preset: {self._routing_profile})")
        except ImportError:
            logger.warning("[ZeroTokenRouter] Mini Scorer not available")
        
        # GFlowNet / ReActPlanner 関連の初期化（execute_loopで使用されるため必須）
        self._use_gflownet = False
        self._gflownet_explorer = None
        self._react_planner = None
        self._hsa_memory = None
        
        # GFlowNet Explorer の初期化(遅延インポート)
        try:
            import os
            self._use_gflownet = os.getenv("USE_GFLOWNET", "false").lower() == "true"
            from .gflownet_explorer import GFlowNetExplorer
            from .gflownet_explorer import ExplorationPolicy
            exploration_policy_str = os.getenv("GFLOWNET_POLICY", "adaptive").lower()
            exploration_policy = ExplorationPolicy.ADAPTIVE
            if exploration_policy_str == "divergent":
                exploration_policy = ExplorationPolicy.DIVERGENT
            elif exploration_policy_str == "convergent":
                exploration_policy = ExplorationPolicy.CONVERGENT
            
            self._gflownet_explorer = GFlowNetExplorer(
                num_branches=int(os.getenv("GFLOWNET_BRANCHES", "3")),
                sampling_temperature=float(os.getenv("GFLOWNET_TEMPERATURE", "1.0")),
                zero_token_router=None,  # 循環参照を避けるため, 後で設定
                hsa_memory=self._hsa_memory,
                pattern_registry=self._pattern_registry,
                exploration_policy=exploration_policy,
            )
            # 循環参照を避けるため, 後で設定
            if self._gflownet_explorer:
                self._gflownet_explorer.zero_token_router = self
            use_gflownet = getattr(self, "_use_gflownet", False)
            if use_gflownet:
                logger.info("[ZeroTokenRouter] GFlowNet Explorer enabled (USE_GFLOWNET=true)")
            else:
                logger.info("[ZeroTokenRouter] GFlowNet Explorer initialized but disabled (USE_GFLOWNET=false)")
        except ImportError:
            logger.debug("[ZeroTokenRouter] GFlowNet Explorer not available")
        except Exception as e:
            logger.warning(f"[ZeroTokenRouter] GFlowNet Explorer initialization failed: {e}")
        
        # ReActPlanner の初期化(遅延インポート)
        try:
            from .react_planner import ReActPlanner
            self._react_planner = ReActPlanner()
            logger.info("[ZeroTokenRouter] ReActPlanner available")
        except ImportError:
            logger.debug("[ZeroTokenRouter] ReActPlanner not available")
        except Exception as e:
            logger.warning(f"[ZeroTokenRouter] ReActPlanner initialization failed: {e}")
        
        # HSA Memory の初期化(遅延インポート)
        try:
            from .hsa_memory import HSAMemory
            self._hsa_memory = HSAMemory()
            logger.info("[ZeroTokenRouter] HSA Memory available")
        except ImportError:
            logger.debug("[ZeroTokenRouter] HSA Memory not available")
        except Exception as e:
            logger.warning(f"[ZeroTokenRouter] HSA Memory initialization failed: {e}")
        
        # 初期化完了ログ（起動確認用）
        logger.info(f"[ZeroTokenRouter] Initialized: use_gflownet={self._use_gflownet}, has_gflownet={self._gflownet_explorer is not None}, has_react={self._react_planner is not None}, has_hsa={self._hsa_memory is not None}")
    
    def set_routing_profile(
        self,
        profile: str,
        train_mini: Optional[str] = None,
        task_type: Optional[str] = None,
    ) -> None:
        """
        ルーティングプロファイルを設定(HSA Memory を参照して自動調整)
        
        Parameters
        ----------
        profile : str
            プロファイル名("conservative", "explore", "train")
        train_mini : Optional[str]
            育成対象のMini名(train プロファイル使用時)
        task_type : Optional[str]
            タスクタイプ(HSA を参照して自動調整する場合)
        """
        # HSA Memory を参照してプロファイルを自動調整
        if task_type and self._hsa_memory:
            try:
                task_summary = self._hsa_memory.get_task_summary(task_type)
                success_rate = task_summary.get("success_rate", 0.0)
                bad_patterns = task_summary.get("bad_patterns", [])
                
                # 成功率が低い, または失敗パターンが多い場合は explore に寄せる
                if success_rate < 0.5 or len(bad_patterns) > 3:
                    if profile == "conservative":
                        logger.info(
                            f"[ZeroTokenRouter] Auto-adjusting profile to 'explore' "
                            f"for task '{task_type}' (low success_rate={success_rate:.2f})"
                        )
                        profile = "explore"
                # 成功率が高い場合は conservative に寄せる
                elif success_rate >= 0.9:
                    if profile == "explore":
                        logger.info(
                            f"[ZeroTokenRouter] Auto-adjusting profile to 'conservative' "
                            f"for task '{task_type}' (high success_rate={success_rate:.2f})"
                        )
                        profile = "conservative"
            except Exception as e:
                logger.warning(f"[ZeroTokenRouter] Failed to auto-adjust profile from HSA: {e}")
        
        self._routing_profile = profile
        try:
            from .mini_scorer import MiniScorer
            self._mini_scorer = MiniScorer(preset=profile, train_mini=train_mini)
            logger.info(f"[ZeroTokenRouter] Routing profile changed to: {profile}")
        except ImportError:
            logger.warning("[ZeroTokenRouter] MiniScorer not available for routing profile change")
        
        # ReAct Planner の初期化
        self._react_planner = None
        try:
            from .react_planner import ReActPlanner
            self._react_planner = ReActPlanner()
            logger.info("[ZeroTokenRouter] ReAct Planner enabled")
        except ImportError:
            logger.warning("[ZeroTokenRouter] ReAct Planner not available")
        
        # Experience Scorer の初期化(パターン更新用)
        self._experience_scorer = None
        try:
            from .experience_scorer import ExperienceScorer
            self._experience_scorer = ExperienceScorer()
            logger.info("[ZeroTokenRouter] Experience Scorer enabled")
        except ImportError:
            logger.warning("[ZeroTokenRouter] Experience Scorer not available")
        
        # Loop Logger の初期化(ログ記録用)
        self._loop_logger = None
        try:
            from .loop_logger import LoopLogger
            self._loop_logger = LoopLogger()
            logger.info("[ZeroTokenRouter] Loop Logger enabled")
        except ImportError:
            logger.warning("[ZeroTokenRouter] Loop Logger not available")
        
        # HSA Memory の初期化(長期記憶用)
        self._hsa_memory = None
        try:
            from .hsa_memory import HSAMemory
            self._hsa_memory = HSAMemory()
            logger.info("[ZeroTokenRouter] HSA Memory enabled")
        except ImportError:
            logger.warning("[ZeroTokenRouter] HSA Memory not available")
        
        # GFlowNet Explorer の初期化(探索最適化用)
        self._gflownet_explorer = None
        # 環境変数で有効化可能
        import os
        self._use_gflownet = os.getenv("USE_GFLOWNET", "false").lower() == "true"
        try:
            from .gflownet_explorer import GFlowNetExplorer
            from .gflownet_explorer import ExplorationPolicy
            exploration_policy_str = os.getenv("GFLOWNET_POLICY", "adaptive").lower()
            exploration_policy = ExplorationPolicy.ADAPTIVE
            if exploration_policy_str == "divergent":
                exploration_policy = ExplorationPolicy.DIVERGENT
            elif exploration_policy_str == "convergent":
                exploration_policy = ExplorationPolicy.CONVERGENT
            
            self._gflownet_explorer = GFlowNetExplorer(
                num_branches=int(os.getenv("GFLOWNET_BRANCHES", "3")),
                sampling_temperature=float(os.getenv("GFLOWNET_TEMPERATURE", "1.0")),
                zero_token_router=None,  # 循環参照を避けるため, 後で設定
                hsa_memory=self._hsa_memory,
                pattern_registry=self._pattern_registry,
                exploration_policy=exploration_policy,
            )
            # 循環参照を避けるため, 後で設定
            if self._gflownet_explorer:
                self._gflownet_explorer.zero_token_router = self
            use_gflownet = getattr(self, "_use_gflownet", False)
            if use_gflownet:
                logger.info("[ZeroTokenRouter] GFlowNet Explorer enabled (USE_GFLOWNET=true)")
            else:
                logger.info("[ZeroTokenRouter] GFlowNet Explorer initialized but disabled (USE_GFLOWNET=false)")
        except ImportError:
            logger.warning("[ZeroTokenRouter] GFlowNet Explorer not available")
    
    def enable_gflownet(self, num_branches: int = 3, sampling_temperature: float = 1.0) -> None:
        """
        GFlowNet Explorer を有効化
        
        Parameters
        ----------
        num_branches : int
            探索ブランチ数
        sampling_temperature : float
            サンプリング温度
        """
        if self._gflownet_explorer:
            self._gflownet_explorer.num_branches = num_branches
            self._gflownet_explorer.sampling_temperature = sampling_temperature
            self._use_gflownet = True
            logger.info(f"[ZeroTokenRouter] GFlowNet Explorer enabled (branches={num_branches}, temp={sampling_temperature})")
        else:
            logger.warning("[ZeroTokenRouter] GFlowNet Explorer not available")
    
    def disable_gflownet(self) -> None:
        """GFlowNet Explorer を無効化"""
        if hasattr(self, "_use_gflownet"):
            self._use_gflownet = False
        logger.info("[ZeroTokenRouter] GFlowNet Explorer disabled")
    
    def calculate_residual_score(
        self,
        response: ZeroTokenResponse,
        request: ZeroTokenRequest,
        expected_next: Optional[str] = None,
    ) -> float:
        """
        行動残差スコアを計算
        
        Miniの判断が「理想的な判断」からどれだけズレているかを数値化
        
        Parameters
        ----------
        response : ZeroTokenResponse
            Miniからのレスポンス
        request : ZeroTokenRequest
            元のリクエスト
        expected_next : Optional[str]
            期待される次の操作（Noneの場合は推測）
        
        Returns
        -------
        float
            残差スコア（0.0に近いほど理想的な判断、大きいほどズレがある）
        """
        residual = 0.0
        
        # 1. エラー時の残差（エラーは大きなズレ）
        if response.result == "error":
            residual += 1.0
        
        # 2. confidenceの逆転（低いconfidenceは残差が大きい）
        confidence_residual = 1.0 - response.confidence
        residual += confidence_residual * 0.3
        
        # 3. 次の操作の妥当性（期待される操作と異なる場合は残差）
        if expected_next and response.next:
            if response.next != expected_next:
                # 操作が異なる場合は残差を追加
                residual += 0.2
        
        # 4. 操作の連続性チェック（op → next の妥当性）
        op_to_next_map = {
            "clarify": ["check", "generate", "done"],
            "check": ["fix", "generate", "done"],
            "fix": ["check", "done"],
            "generate": ["check", "execute", "done"],
            "execute": ["check", "done"],
        }
        if response.next and request.op in op_to_next_map:
            valid_nexts = op_to_next_map[request.op]
            if response.next not in valid_nexts:
                # 無効な次の操作は大きな残差
                residual += 0.5
        
        # 5. 部分的な成功は中程度の残差
        if response.result == "partial":
            residual += 0.3
        
        return min(residual, 2.0)  # 最大2.0に制限
    
    def select_mini(self, op: str) -> Optional[str]:
        """
        操作タイプから Mini 名を取得
        
        Parameters
        ----------
        op : str
            操作タイプ
        
        Returns
        -------
        Optional[str]
            Mini 名(見つからない場合 None)
        """
        return self.op_to_mini.get(op)
    
    def dispatch(
        self,
        request: ZeroTokenRequest,
        timeout: float = 10.0,
    ) -> ZeroTokenResponse:
        """
        Mini にリクエストを送信してレスポンスを取得
        
        Parameters
        ----------
        request : ZeroTokenRequest
            ゼロトークンリクエスト
        timeout : float
            タイムアウト(秒)
        
        Returns
        -------
        ZeroTokenResponse
            ゼロトークンレスポンス
        """
        mini_name = self.select_mini(request.op)
        if not mini_name:
            logger.error(f"[ZeroTokenRouter] Unknown operation: {request.op}")
            return ZeroTokenResponse(
                result="error",
                next="abort",
                confidence=0.0,
                error={
                    "code": "UNKNOWN_OP",
                    "message": f"Unknown operation: {request.op}",
                    "suggestion": "abort"
                }
            )
        
        mini_config = self.mini_configs.get(mini_name)
        if not mini_config:
            logger.error(f"[ZeroTokenRouter] Mini not configured: {mini_name}")
            return ZeroTokenResponse(
                result="error",
                next="abort",
                confidence=0.0,
                error={
                    "code": "MINI_NOT_CONFIGURED",
                    "message": f"Mini not configured: {mini_name}",
                    "suggestion": "abort"
                }
            )
        
        url = mini_config.get("url") or f"http://127.0.0.1:{mini_config.get('port')}"
        endpoint = f"{url}/zero_token/execute"
        
        logger.info(f"[dispatch] Calling mini: {mini_name}, endpoint: {endpoint}")
        logger.info(f"[dispatch] Request: op={request.op}, intent={request.intent}, args_keys={list(request.args.keys()) if request.args else []}")
        
        try:
            # Pydantic v2 互換性: model_dump() を優先, なければ dict()
            request_dict = request.model_dump() if hasattr(request, 'model_dump') else request.dict()
            logger.info(f"[dispatch] Request dict keys: {list(request_dict.keys())}")
            
            response = requests.post(
                endpoint,
                json=request_dict,
                timeout=timeout,
            )
            response.raise_for_status()
            
            result = response.json()
            response_obj = ZeroTokenResponse(**result)
            
            # 残差スコアを計算して付与
            residual_score = self.calculate_residual_score(response_obj, request)
            response_obj.residual_score = residual_score
            
            logger.debug(f"[ZeroTokenRouter] Calculated residual_score: {residual_score:.3f} for {mini_name}")
            
            return response_obj
        
        except requests.exceptions.RequestException as e:
            logger.error(f"[ZeroTokenRouter] Request failed: {e}")
            return ZeroTokenResponse(
                result="error",
                next="abort",
                confidence=0.0,
                error={
                    "code": "REQUEST_FAILED",
                    "message": str(e),
                    "suggestion": "fallback_natural"
                }
            )
        except Exception as e:
            logger.error(f"[ZeroTokenRouter] Unexpected error: {e}")
            return ZeroTokenResponse(
                result="error",
                next="abort",
                confidence=0.0,
                error={
                    "code": "UNEXPECTED_ERROR",
                    "message": str(e),
                    "suggestion": "fallback_natural"
                }
            )
    
    def dispatch_multi(
        self,
        request: ZeroTokenRequest,
        mini_names: List[str],
        timeout: float = 10.0,
        mini_candidates_info: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Tuple[str, ZeroTokenResponse]]:
        """
        複数のMiniに並列でリクエストを送信
        
        Parameters
        ----------
        request : ZeroTokenRequest
            ゼロトークンリクエスト
        mini_names : List[str]
            Mini名（mini_id）のリスト
        timeout : float
            タイムアウト(秒)
        mini_candidates_info : Optional[List[Dict[str, Any]]]
            候補情報のリスト（port/urlを含む）。指定されない場合はmini_configsから取得を試みる
        
        Returns
        -------
        List[Tuple[str, ZeroTokenResponse]]
            (Mini名, レスポンス)のリスト
        """
        results = []
        
        # 候補情報をマッピング（mini_id -> 情報）
        candidates_map = {}
        if mini_candidates_info:
            for info in mini_candidates_info:
                mini_id = info.get("mini_id", "")
                if mini_id:
                    candidates_map[mini_id] = info
                    logger.debug(f"[dispatch_multi] Mapped candidate: {mini_id} -> {info.get('url', 'N/A')}")
        
        logger.info(f"[dispatch_multi] Candidates map size: {len(candidates_map)}, mini_names: {mini_names}")
        
        def call_mini(mini_name: str) -> Tuple[str, ZeroTokenResponse]:
            # まず候補情報から取得を試みる
            candidate_info = candidates_map.get(mini_name)
            if candidate_info:
                url = candidate_info.get("url") or f"http://{candidate_info.get('host', '127.0.0.1')}:{candidate_info.get('port')}"
                endpoint = f"{url}/zero_token/execute"
                logger.debug(f"[dispatch_multi] Using candidate info for {mini_name}: {endpoint}")
            else:
                logger.debug(f"[dispatch_multi] Candidate info not found for {mini_name}, trying mini_configs")
                # フォールバック: mini_configsから取得
                mini_config = self.mini_configs.get(mini_name)
                if not mini_config:
                    return (mini_name, ZeroTokenResponse(
                        result="error",
                        next="abort",
                        confidence=0.0,
                        error={
                            "code": "MINI_NOT_CONFIGURED",
                            "message": f"Mini not configured: {mini_name}",
                        }
                    ))
                
                url = mini_config.get("url") or f"http://127.0.0.1:{mini_config.get('port')}"
                endpoint = f"{url}/zero_token/execute"
            
            try:
                request_dict = request.model_dump() if hasattr(request, 'model_dump') else request.dict()
                response = requests.post(
                    endpoint,
                    json=request_dict,
                    timeout=timeout,
                )
                response.raise_for_status()
                result = response.json()
                response_obj = ZeroTokenResponse(**result)
                
                # 残差スコアを計算して付与
                residual_score = self.calculate_residual_score(response_obj, request)
                response_obj.residual_score = residual_score
                
                return (mini_name, response_obj)
            except Exception as e:
                logger.debug(f"[ZeroTokenRouter] Mini {mini_name} request failed: {e}")
                return (mini_name, ZeroTokenResponse(
                    result="error",
                    next="abort",
                    confidence=0.0,
                    error={
                        "code": "REQUEST_FAILED",
                        "message": str(e),
                    }
                ))
        
        # 並列実行
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(mini_names)) as executor:
            future_to_mini = {executor.submit(call_mini, name): name for name in mini_names}
            for future in concurrent.futures.as_completed(future_to_mini):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    mini_name = future_to_mini[future]
                    logger.error(f"[ZeroTokenRouter] Mini {mini_name} execution failed: {e}")
                    results.append((mini_name, ZeroTokenResponse(
                        result="error",
                        next="abort",
                        confidence=0.0,
                        error={"code": "EXECUTION_ERROR", "message": str(e)}
                    )))
        
        return results
    
    def integrate_responses(
        self,
        responses: List[Tuple[str, ZeroTokenResponse]],
        strategy: str = "weighted_majority"
    ) -> ZeroTokenResponse:
        """
        複数のMiniからの回答を統合して最適解を導出
        
        Parameters
        ----------
        responses : List[Tuple[str, ZeroTokenResponse]]
            (Mini名, レスポンス)のリスト
        strategy : str
            統合戦略 ("weighted_majority", "consensus", "best_confidence", "weighted_average")
        
        Returns
        -------
        ZeroTokenResponse
            統合されたレスポンス
        """
        if not responses:
            return ZeroTokenResponse(
                result="error",
                next="abort",
                confidence=0.0,
                error={"code": "NO_RESPONSES", "message": "No responses to integrate"}
            )
        
        # 成功したレスポンスのみをフィルタ
        successful = [(name, resp) for name, resp in responses if resp.result == "ok"]
        
        if not successful:
            # 全て失敗した場合は最初のエラーを返す
            return responses[0][1]
        
        if len(successful) == 1:
            return successful[0][1]
        
        if strategy == "weighted_majority":
            return self._integrate_weighted_majority(successful)
        elif strategy == "consensus":
            return self._integrate_consensus(successful)
        elif strategy == "best_confidence":
            return self._integrate_best_confidence(successful)
        elif strategy == "weighted_average":
            return self._integrate_weighted_average(successful)
        else:
            # デフォルトはweighted_majority
            return self._integrate_weighted_majority(successful)
    
    def _integrate_weighted_majority(
        self,
        responses: List[Tuple[str, ZeroTokenResponse]]
    ) -> ZeroTokenResponse:
        """
        信頼度で重み付けした多数決統合（残差スコアを考慮）
        """
        # next操作の投票（信頼度と残差の逆数を重みとして使用）
        next_votes: Dict[str, float] = {}
        total_confidence = 0.0
        total_weight = 0.0
        
        for mini_name, resp in responses:
            if resp.next:
                # 残差が小さいほど重みが大きくなる（残差の逆数を使用）
                residual = resp.residual_score if resp.residual_score is not None else 1.0
                residual_weight = 1.0 / (1.0 + residual)  # 残差0.0→重み1.0, 残差1.0→重み0.5
                
                # 信頼度と残差重みの組み合わせ
                weight = resp.confidence * residual_weight
                next_votes[resp.next] = next_votes.get(resp.next, 0.0) + weight
                total_confidence += resp.confidence
                total_weight += weight
        
        # 最も得票の多いnext操作
        selected_next = max(next_votes.items(), key=lambda x: x[1])[0] if next_votes else None
        
        # 平均信頼度
        avg_confidence = total_confidence / len(responses) if responses else 0.0
        
        # 統合された残差スコア（重み付き平均）
        avg_residual = 0.0
        residual_sum = 0.0
        for mini_name, resp in responses:
            residual = resp.residual_score if resp.residual_score is not None else 1.0
            weight = resp.confidence * (1.0 / (1.0 + residual))
            avg_residual += residual * weight
            residual_sum += weight
        avg_residual = avg_residual / residual_sum if residual_sum > 0 else 1.0
        
        # データを統合（複数のdataをマージ）
        integrated_data = {}
        for mini_name, resp in responses:
            if resp.data:
                # 各Miniのデータを信頼度で重み付けしてマージ
                for key, value in resp.data.items():
                    if key not in integrated_data:
                        integrated_data[key] = []
                    integrated_data[key].append({
                        "value": value,
                        "confidence": resp.confidence,
                        "mini": mini_name
                    })
        
        # 統合データを処理（重複を除去、または平均を取る）
        processed_data = {}
        for key, values in integrated_data.items():
            if len(values) == 1:
                processed_data[key] = values[0]["value"]
            else:
                # 複数の値がある場合は、最も信頼度の高いものを選ぶ
                best = max(values, key=lambda x: x["confidence"])
                processed_data[key] = best["value"]
        
        logger.info(
            f"[ZeroTokenRouter] Integrated {len(responses)} responses: "
            f"next={selected_next}, confidence={avg_confidence:.2f}, residual={avg_residual:.3f}"
        )
        
        return ZeroTokenResponse(
            result="ok",
            next=selected_next,
            confidence=avg_confidence,
            residual_score=avg_residual,
            data=processed_data if processed_data else None
        )
    
    def _integrate_consensus(
        self,
        responses: List[Tuple[str, ZeroTokenResponse]]
    ) -> ZeroTokenResponse:
        """
        完全一致（コンセンサス）統合
        """
        if not responses:
            return ZeroTokenResponse(
                result="error",
                next="abort",
                confidence=0.0,
                error={"code": "NO_RESPONSES", "message": "No responses"}
            )
        
        # next操作の一致をチェック
        next_ops = [resp.next for _, resp in responses if resp.next]
        if next_ops:
            most_common_next = Counter(next_ops).most_common(1)[0][0]
            consensus_count = Counter(next_ops).most_common(1)[0][1]
            consensus_ratio = consensus_count / len(next_ops)
            
            if consensus_ratio >= 0.5:  # 50%以上で合意
                avg_confidence = sum(resp.confidence for _, resp in responses) / len(responses)
                return ZeroTokenResponse(
                    result="ok",
                    next=most_common_next,
                    confidence=avg_confidence * consensus_ratio,  # 合意率で信頼度を調整
                    data=responses[0][1].data  # 最初のデータを使用
                )
        
        # 合意が取れない場合はweighted_majorityにフォールバック
        return self._integrate_weighted_majority(responses)
    
    def _integrate_best_confidence(
        self,
        responses: List[Tuple[str, ZeroTokenResponse]]
    ) -> ZeroTokenResponse:
        """
        最も信頼度の高い回答を選択
        """
        best = max(responses, key=lambda x: x[1].confidence)
        logger.info(
            f"[ZeroTokenRouter] Selected best confidence: {best[0]}, "
            f"confidence={best[1].confidence:.2f}"
        )
        return best[1]
    
    def _integrate_weighted_average(
        self,
        responses: List[Tuple[str, ZeroTokenResponse]]
    ) -> ZeroTokenResponse:
        """
        信頼度で重み付けした平均統合（数値データ向け）
        """
        # next操作はweighted_majorityと同じ
        return self._integrate_weighted_majority(responses)
    
    def dispatch_with_integration(
        self,
        request: ZeroTokenRequest,
        mini_names: Optional[List[str]] = None,
        timeout: float = 10.0,
        integration_strategy: Optional[str] = None,
        use_integration: bool = True,
    ) -> ZeroTokenResponse:
        """
        Miniにリクエストを送信（統合対応版）
        
        複数のMini候補がある場合は並列実行して回答を統合
        
        Parameters
        ----------
        request : ZeroTokenRequest
            ゼロトークンリクエスト
        mini_names : Optional[List[str]]
            Mini名のリスト（Noneの場合は単一Mini選択）
        timeout : float
            タイムアウト(秒)
        integration_strategy : str
            統合戦略
        use_integration : bool
            統合を使用するかどうか
        
        Returns
        -------
        ZeroTokenResponse
            統合されたレスポンスまたは単一レスポンス
        """
        # Mini名が指定されていない場合は従来通り単一選択
        if not mini_names or len(mini_names) == 1:
            if mini_names:
                # 指定されたMiniを使用
                mini_name = mini_names[0]
            else:
                # 従来通り選択
                mini_name = self.select_mini(request.op)
            
            if not mini_name:
                return ZeroTokenResponse(
                    result="error",
                    next="abort",
                    confidence=0.0,
                    error={
                        "code": "UNKNOWN_OP",
                        "message": f"Unknown operation: {request.op}",
                    }
                )
            
            # 単一Miniの場合は従来のdispatchを使用
            return self.dispatch(request, timeout)
        
        # 複数Miniの場合は並列実行して統合
        if use_integration and len(mini_names) > 1:
            # ExperienceCurveからタスクタイプを抽出
            task_type = self._extract_task_type_from_request(request)
            
            # ExperienceCurveでMiniをスコア順にソート
            experience_curve = _get_experience_curve()
            if experience_curve:
                ranked = experience_curve.rank_minis(task_type, mini_names, consider_synergy=True)
                # スコア順に並び替え
                mini_names = [name for name, _ in ranked]
                logger.info(
                    f"[ZeroTokenRouter] Ranked minis by ExperienceCurve: "
                    f"{[(name, score) for name, score in ranked]}"
                )
            
            # 統合戦略が指定されていない場合はExperienceCurveから推奨を取得
            if integration_strategy is None:
                experience_curve = _get_experience_curve()
                if experience_curve:
                    available_strategies = ["weighted_majority", "consensus", "best_confidence", "weighted_average"]
                    recommended = experience_curve.recommend_strategy(task_type, available_strategies)
                    if recommended:
                        integration_strategy = recommended
                        logger.info(
                            f"[ZeroTokenRouter] ExperienceCurve recommended strategy: "
                            f"{recommended} for task_type={task_type}"
                        )
                    else:
                        integration_strategy = "weighted_majority"  # デフォルト
                else:
                    integration_strategy = "weighted_majority"  # デフォルト
            
            logger.info(
                f"[ZeroTokenRouter] Dispatching to {len(mini_names)} minis with integration: "
                f"{mini_names}, strategy={integration_strategy}"
            )
            
            # 候補情報を取得（dispatch_with_integrationの呼び出し元から渡された場合は使用）
            mini_candidates_info = getattr(self, '_current_candidates_info', None)
            
            start_time = time.time()
            responses = self.dispatch_multi(request, mini_names, timeout, mini_candidates_info=mini_candidates_info)
            elapsed_ms = (time.time() - start_time) * 1000
            
            # 各Miniの結果を収集（ログ用）
            per_mini_results = []
            selected_minis = set()  # 統合結果に採用されたMini
            
            # 統合結果を計算
            integrated = self.integrate_responses(responses, strategy=integration_strategy)
            
            # selected判定（簡易的に、confidenceが高いMiniを選択されたとみなす）
            responses_sorted = sorted(responses, key=lambda x: x[1].confidence, reverse=True)
            if responses_sorted:
                top_confidence = responses_sorted[0][1].confidence
                selected_minis.add(responses_sorted[0][0])
            
            # per_mini_resultsを作成
            for mini_name, resp in responses:
                per_mini_results.append({
                    "name": mini_name,
                    "confidence": resp.confidence,
                    "residual_score": resp.residual_score if resp.residual_score is not None else None,
                    "latency_ms": elapsed_ms / len(responses),  # 簡易的な見積もり
                    "selected": mini_name in selected_minis,
                    "response": resp.dict() if hasattr(resp, "dict") else resp.model_dump(),
                })
            
            # ExperienceLoggerにログを記録
            experience_logger = _get_experience_logger()
            logger.info(f"[ZeroTokenRouter] ExperienceLogger status: {experience_logger is not None}")
            if experience_logger:
                try:
                    task_summary = request.intent or f"{request.op} operation"
                    logger.info(f"[ZeroTokenRouter] Logging experience: task={task_summary}, minis={mini_names}, strategy={integration_strategy}")
                    
                    # 自動品質評価：エラーがなく、confidenceが高い場合は"good"とする
                    auto_quality = None
                    if integrated.error is None:
                        if integrated.confidence >= 0.8:
                            auto_quality = "good"
                        elif integrated.confidence >= 0.5:
                            auto_quality = "ok"
                        else:
                            auto_quality = "partial"
                    else:
                        auto_quality = "failure"
                    
                    task_id = experience_logger.log_integration_attempt(
                        task_summary=task_summary,
                        used_minis=mini_names,
                        integration_strategy=integration_strategy,
                        per_mini_results=per_mini_results,
                        final_response=integrated.dict() if hasattr(integrated, 'dict') else integrated.model_dump(),
                        response=integrated.dict() if hasattr(integrated, 'dict') else integrated.model_dump(),
                    )
                    
                    # 自動品質評価を設定
                    if auto_quality:
                        experience_logger.update_decision_quality(
                            task_id=task_id,
                            quality=auto_quality,
                            score=integrated.confidence if integrated.error is None else 0.0
                        )
                        logger.info(f"[ZeroTokenRouter] Auto quality set: {auto_quality} (confidence={integrated.confidence:.2f})")
                    
                    logger.info(f"[ZeroTokenRouter] ExperienceLogger logged successfully: task_id={task_id}, log_file={experience_logger.log_file}")
                except Exception as e:
                    import traceback
                    logger.error(f"[ZeroTokenRouter] Failed to log experience: {e}\n{traceback.format_exc()}")
            else:
                logger.warning("[ZeroTokenRouter] ExperienceLogger is None - logging skipped")
            
            logger.info(
                f"[ZeroTokenRouter] Integration complete: "
                f"next={integrated.next}, confidence={integrated.confidence:.2f}"
            )
            
            return integrated
        else:
            # 統合を使用しない場合は最初のMiniのみ使用
            return self.dispatch(request, timeout)
    
    def _extract_task_type_from_request(self, request: ZeroTokenRequest) -> str:
        """リクエストからタスクタイプを抽出"""
        intent = request.intent or ""
        args_text = str(request.args or "")
        
        # intentとargsからタスクタイプを推測
        combined = (intent + " " + args_text).lower()
        
        if "要約" in combined or "summarize" in combined:
            return "summarize"
        elif "修正" in combined or "fix" in combined:
            return "fix"
        elif "生成" in combined or "generate" in combined:
            return "generate"
        elif "分析" in combined or "analyze" in combined:
            return "analyze"
        elif "チェック" in combined or "check" in combined:
            return "check"
        else:
            return "general"
    
    def route(
        self,
        response: ZeroTokenResponse,
        current_step_index: int = 0,
        task_type: Optional[str] = None,
        target: Optional[str] = None,
        step_history: Optional[List[str]] = None,
    ) -> ZeroTokenRouteResult:
        """
        レスポンスに基づいて次の操作を決定(ルーティング)
        
        Parameters
        ----------
        response : ZeroTokenResponse
            ゼロトークンレスポンス
        
        Returns
        -------
        ZeroTokenRouteResult
            ルーティング結果
        """
        # ルール1: 成功 + 次の操作が指定されている
        if response.result == "ok" and response.next:
            if response.next == "done":
                return ZeroTokenRouteResult(
                    action="done",
                    reason="Task completed successfully",
                    confidence=response.confidence
                )
            elif response.next == "abort":
                return ZeroTokenRouteResult(
                    action="abort",
                    reason="Task aborted by Mini",
                    confidence=response.confidence
                )
            else:
                # Good Pattern を参照してルーティングを最適化
                optimized_next, pattern_metadata = self._optimize_routing_with_pattern(
                    response.next,
                    current_step_index=current_step_index,
                    task_type=task_type,
                    target=target,
                    step_history=step_history or [],
                )
                
                target_mini = self.select_mini(optimized_next)
                reason = f"Next operation: {optimized_next}"
                if optimized_next != response.next:
                    reason += f" (optimized from {response.next} via Good Pattern)"
                
                # 残差スコアを考慮してルーティングの信頼度を調整
                route_confidence = response.confidence
                if response.residual_score is not None:
                    # 残差が大きいほど信頼度を下げる
                    route_confidence = response.confidence * (1.0 - response.residual_score * 0.3)
                    route_confidence = max(0.0, min(1.0, route_confidence))
                
                return ZeroTokenRouteResult(
                    action=optimized_next,
                    target_mini=target_mini,
                    reason=reason,
                    confidence=route_confidence,
                    residual_score=response.residual_score
                )
        
        # ルール2: エラー + 修正推奨
        if response.result == "error" and response.next == "fix":
            return ZeroTokenRouteResult(
                action="fix",
                target_mini=self.select_mini("fix"),
                reason="Error detected, fix recommended",
                confidence=response.confidence
            )
        
        # ルール3: エラー + リトライ推奨
        if response.result == "error" and response.next == "retry":
            return ZeroTokenRouteResult(
                action="retry",
                target_mini=self.select_mini(response.next),
                reason="Error detected, retry recommended",
                confidence=response.confidence
            )
        
        # ルール4: 部分的な成功
        if response.result == "partial":
            return ZeroTokenRouteResult(
                action=response.next or "check",
                target_mini=self.select_mini(response.next or "check"),
                reason="Partial success, continue",
                confidence=response.confidence
            )
        
        # デフォルト: フォールバック
        return ZeroTokenRouteResult(
            action="fallback_natural",
            reason="No clear routing decision, fallback to natural language",
            confidence=0.5
        )
    
    def _optimize_routing_with_pattern(
        self,
        default_next: str,
        current_step_index: int = 0,
        task_type: Optional[str] = None,
        target: Optional[str] = None,
        step_history: Optional[List[str]] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Good Pattern を参照してルーティングを最適化
        
        Parameters
        ----------
        default_next : str
            デフォルトの次の操作
        current_step_index : int
            現在のステップインデックス
        task_type : Optional[str]
            タスクタイプ
        target : Optional[str]
            ターゲット
        step_history : Optional[List[str]]
            ステップ履歴
        
        Returns
        -------
        Tuple[str, Dict[str, Any]]
            (最適化された次の操作, パターンメタデータ)
        """
        if not self.use_pattern_registry or not self._pattern_registry:
            return default_next, {"pattern_applied": False}
        
        # Good Pattern を検索
        good_patterns = self._pattern_registry.get_good_patterns()
        if not good_patterns:
            return default_next, {"pattern_applied": False}
        
        # 現在のステップ履歴と一致するパターンを検索
        matching_patterns = []
        for pattern in good_patterns:
            pattern_steps = pattern.get("steps", [])
            if len(pattern_steps) > current_step_index:
                # 現在のステップまで一致するかチェック
                if step_history and len(step_history) > 0:
                    # ステップ履歴の最後の要素とパターンの現在位置を比較
                    if pattern_steps[current_step_index] == step_history[-1]:
                        matching_patterns.append(pattern)
                else:
                    # ステップ履歴がない場合は, パターンの最初のステップをチェック
                    if current_step_index == 0:
                        matching_patterns.append(pattern)
        
        # 一致するパターンが見つかった場合
        if matching_patterns:
            # 最も信頼度の高いパターンを選択
            best_pattern = max(matching_patterns, key=lambda p: p.get("confidence", 0.0))
            pattern_steps = best_pattern.get("steps", [])
            
            # 次のステップを取得
            if len(pattern_steps) > current_step_index + 1:
                next_step = pattern_steps[current_step_index + 1]
                # パターンの操作とデフォルトの操作が互換性があるかチェック
                if self._is_compatible_operation(next_step, default_next):
                    return next_step, {
                        "pattern_applied": True,
                        "pattern_hash": best_pattern.get("hash", ""),
                        "pattern_confidence": best_pattern.get("confidence", 0.0),
                    }
        
        # Good Pattern が見つからない, または一致しない場合はデフォルトを使用
        return default_next, {"pattern_applied": False}
    
    def _is_compatible_operation(self, pattern_op: str, default_op: str) -> bool:
        """
        パターンの操作とデフォルトの操作が互換性があるかチェック
        
        Parameters
        ----------
        pattern_op : str
            パターンの操作
        default_op : str
            デフォルトの操作
        
        Returns
        -------
        bool
            互換性があるかどうか
        """
        # 完全一致
        if pattern_op == default_op:
            return True
        
        # 互換性マトリックス
        compatible_ops = {
            "clarify": ["analyze", "clarify"],
            "fix": ["fix", "check"],
            "check": ["check", "verify"],
            "generate": ["generate", "create"],
            "execute": ["execute", "run"],
        }
        compatible_list = compatible_ops.get(pattern_op, [])
        return default_op in compatible_list
    
    def execute_loop(
        self,
        initial_request: ZeroTokenRequest,
        max_iterations: int = 10,
        use_planning: bool = True,
    ) -> Tuple[List[ZeroTokenResponse], List[float], List[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        ゼロトークン通信ループを実行
        
        Parameters
        ----------
        initial_request : ZeroTokenRequest
            初期リクエスト
        max_iterations : int
            最大反復回数
        use_planning : bool
            プランニングを使用するか
        
        Returns
        -------
        Tuple[List[ZeroTokenResponse], List[float], List[Dict[str, Any]], Optional[Dict[str, Any]]]
            実行履歴, ステップごとの実行時間, パターン使用情報, Plan情報
        """
        logger.info(f"[execute_loop] START: op={initial_request.op}, intent={initial_request.intent}, max_iterations={max_iterations}")
        
        try:
            history: List[ZeroTokenResponse] = []
            step_durations: List[float] = []
            pattern_usage: List[Dict[str, Any]] = []  # パターン使用情報
            step_history: List[str] = []  # ステップ履歴(パターン検索用)
            current_request = initial_request
            
            # タスクタイプとターゲットを取得(パターン検索用)
            task_type = initial_request.intent
            target = ""
            if initial_request.args:
                target = initial_request.args.get("name", initial_request.args.get("target", ""))
            
            logger.info(f"[execute_loop] task_type={task_type}, target={target[:50] if target else 'N/A'}")
            
            # Planning Context を構築
            try:
                planning_context = self._build_planning_context(initial_request)
                logger.info(f"[execute_loop] planning_context built: {planning_context is not None}")
            except Exception as e:
                logger.warning(f"[execute_loop] Failed to build planning context: {e}")
                planning_context = None
            
            # 簡単タスクかどうかを判定
            try:
                is_simple = self._is_simple_task(initial_request, planning_context)
                logger.info(f"[execute_loop] is_simple={is_simple}")
            except Exception as e:
                logger.warning(f"[execute_loop] Failed to check if simple task: {e}")
                is_simple = True  # エラー時は簡単タスクとして扱う
            
            # 複雑タスクの場合は ReActPlanner または GFlowNet Explorer を使用
            if use_planning and not is_simple:
                # GFlowNet Explorer が有効で, 探索が必要な場合（安全な参照）
                use_gflownet = getattr(self, "_use_gflownet", False)
            if use_gflownet and self._gflownet_explorer and self._react_planner:
                result = self._execute_loop_with_gflownet(
                    initial_request,
                    planning_context,
                    max_iterations,
                )
                # 戻り値が4要素の場合はそのまま返す, 3要素の場合はNoneを追加
                if len(result) == 4:
                    return result
                else:
                    return (*result, None)
            # 通常の ReActPlanner を使用
            elif self._react_planner:
                result = self._execute_loop_with_planning(
                    initial_request,
                    planning_context,
                    max_iterations,
                )
                # 戻り値が4要素の場合はそのまま返す, 3要素の場合はNoneを追加
                if len(result) == 4:
                    return result
                else:
                    return (*result, None)
            
            for iteration in range(max_iterations):
                logger.info(f"[execute_loop] Loop iteration {iteration + 1}/{max_iterations}")
                logger.info(f"[execute_loop] Current request: op={current_request.op}, intent={current_request.intent}")
                
                # ステップ開始時間を記録
                step_start_time = time.time()
                
                # Mini にリクエストを送信
                try:
                    logger.info(f"[execute_loop] Dispatching to mini...")
                    response = self.dispatch(current_request)
                    logger.info(f"[execute_loop] Dispatch completed: result={response.result}, next={response.next}")
                except Exception as e:
                    logger.exception(f"[execute_loop] Dispatch failed: {e}")
                    # エラーレスポンスを作成
                    from .zero_token_types import ZeroTokenResponse
                    response = ZeroTokenResponse(
                        result="error",
                        next="abort",
                        confidence=0.0,
                        error={
                            "code": "DISPATCH_ERROR",
                            "message": str(e)
                        }
                    )
                
                # ステップ実行時間を記録
                step_duration_ms = (time.time() - step_start_time) * 1000
                step_durations.append(step_duration_ms)
                logger.info(f"[execute_loop] Step duration: {step_duration_ms:.2f}ms")
                
                # 履歴に追加
                history.append(response)
                logger.info(f"[execute_loop] History length: {len(history)}")
                
                # 現在のステップを履歴に追加
                current_mini = self._extract_mini_from_request(current_request)
                if current_mini:
                    step_history.append(current_mini)
                
                # Good Pattern を参照してルーティングを最適化(execute_loop 内で直接実行)
                optimized_next, pattern_metadata = self._optimize_routing_with_pattern(
                    response.next or "done",
                    current_step_index=len(step_history),
                    task_type=task_type,
                    target=target,
                    step_history=step_history,
                )
                
                # パターン使用情報を記録
                pattern_usage.append(pattern_metadata)
                
                # ルーティング(最適化された next を使用)
                route_result = self.route(
                    response,
                    current_step_index=len(step_history),
                    task_type=task_type,
                    target=target,
                    step_history=step_history,
                )
                # 最適化された next を使用するように route_result を更新
                if pattern_metadata.get("pattern_applied") and optimized_next != response.next:
                    route_result.action = optimized_next
                    route_result.target_mini = self.select_mini(optimized_next)
                    route_result.reason = f"Next operation: {optimized_next} (optimized via Good Pattern: {pattern_metadata.get('pattern_hash', 'unknown')})"
                
                logger.info(f"[execute_loop] Route result: {route_result.action} ({route_result.reason})")
                
                # 終了条件
                if route_result.action in ("done", "abort"):
                    logger.info(f"[execute_loop] Loop terminated: {route_result.action}")
                    break
                
                # フォールバック
                if route_result.action == "fallback_natural":
                    logger.warning(f"[execute_loop] Falling back to natural language mode")
                    break
                
                # 次のリクエストを構築
                if route_result.target_mini and route_result.action in ("check", "fix", "generate", "execute"):
                    # レスポンスの data を args にマージ
                    next_args = current_request.args.copy() if current_request.args else {}
                    if response.data:
                        # generated データがある場合は, check に渡す
                        if "generated" in response.data:
                            next_args["generated"] = True
                            next_args["code"] = response.data["generated"].get("code", "")
                            next_args["files"] = response.data["generated"].get("files", [])
                        # その他のデータもマージ
                        next_args.update({k: v for k, v in response.data.items() if k != "generated"})
                    
                    logger.info(f"[execute_loop] Building next request: op={route_result.action}")
                    current_request = ZeroTokenRequest(
                        op=route_result.action,
                        intent=current_request.intent,  # 意図は維持
                        args=next_args,  # マージした args を使用
                        mode="zero_token"
                    )
                else:
                    logger.warning(f"[execute_loop] Cannot continue loop: {route_result.action}")
                    break
            
            # HSA Memory にイベントを記録
            if self._hsa_memory:
                try:
                    # パターン使用情報を抽出
                    patterns_used = [
                        pu.get("pattern_hash")
                        for pu in pattern_usage
                        if pu.get("pattern_applied") and pu.get("pattern_hash")
                    ]
                    
                    # Self-Correct 統計を抽出
                    self_correct_stats = {
                        "total_checks": 0,
                        "ok_count": 0,
                        "retries": 0,
                    }
                    for response in history:
                        if response.data and "self_check" in response.data:
                            self_check = response.data["self_check"]
                            self_correct_stats["total_checks"] += 1
                            if self_check.get("ok", True):
                                self_correct_stats["ok_count"] += 1
                            self_correct_stats["retries"] += self_check.get("retries", 0)
                    
                    # Mini シーケンスを抽出
                    mini_sequence = [
                        self._extract_mini_from_request(ZeroTokenRequest(
                            op=response.next or "done",
                            intent=task_type,
                            args={},
                            mode="zero_token",
                        ))
                        for response in history
                    ]
                    mini_sequence = [m for m in mini_sequence if m]
                    
                    # 最終ステータスを判定
                    final_success = (
                        history and history[-1].result == "ok" and
                        (history[-1].next == "done" or len(history) >= max_iterations)
                    )
                    
                    # HSA にイベントを追加
                    self._hsa_memory.append_event(
                        task_type=task_type,
                        mini_sequence=mini_sequence,
                        success=final_success,
                        patterns_used=patterns_used,
                        self_correct_stats=self_correct_stats,
                        duration_ms=sum(step_durations) if step_durations else 0.0,
                    )
                except Exception as e:
                    logger.warning(f"[ZeroTokenRouter] Failed to store event in HSA: {e}")
        
            # ステップ実行時間とパターン使用情報をメタデータとして返す(後でログに記録するため)
            logger.info(f"[execute_loop] END: history_len={len(history)}, step_durations_len={len(step_durations)}, pattern_usage_len={len(pattern_usage)}")
            return history, step_durations, pattern_usage, None  # 簡単タスクではPlan情報なし
        except Exception as e:
            logger.exception(f"[execute_loop] Unexpected error: {e}")
            # エラー時は最小限のタプルを返す
            return ([], [], [], None)
    
    def _extract_mini_from_request(self, request: ZeroTokenRequest) -> Optional[str]:
        """
        リクエストから Mini 名を抽出
        
        Parameters
        ----------
        request : ZeroTokenRequest
            リクエスト
        
        Returns
        -------
        Optional[str]
            Mini 名(見つからない場合 None)
        """
        op = request.op
        return self.op_to_mini.get(op, op) if op in self.op_to_mini else op
    
    def _build_planning_context(self, request: ZeroTokenRequest) -> Dict[str, Any]:
        """
        Planning Context を構築
        
        Parameters
        ----------
        request : ZeroTokenRequest
            リクエスト
        
        Returns
        -------
        Dict[str, Any]
            Planning Context
        """
        task_type = request.intent
        target = ""
        metadata = {}
        if request.args:
            target = request.args.get("name", request.args.get("target", ""))
            metadata = request.args.copy()
        
        return {
            "task_type": task_type,
            "target": target,
            "initial_context": metadata,
        }
    
    def _is_simple_task(
        self,
        request: ZeroTokenRequest,
        planning_context: Dict[str, Any],
    ) -> bool:
        """
        簡単タスクかどうかを判定
        
        Parameters
        ----------
        request : ZeroTokenRequest
            リクエスト
        planning_context : Dict[str, Any]
            Planning Context
        
        Returns
        -------
        bool
            簡単タスクかどうか
        """
        task_type = planning_context.get("task_type", "")
        
        # Level 1 タスク(単発系)は簡単タスク
        simple_task_types = [
            "check_code",
            "verify",
            "simple_generate",
        ]
        if task_type in simple_task_types:
            return True
        
        # パターンが既に1つに収束している場合は簡単タスク
        if self._pattern_registry:
            good_patterns = self._pattern_registry.get_good_patterns()
            relevant_patterns = [
                p for p in good_patterns
                if task_type in p.get("metadata", {}).get("task_types", [])
            ]
            if len(relevant_patterns) == 1:
                return True
        
        return False
    
    def _execute_loop_with_planning(
        self,
        initial_request: ZeroTokenRequest,
        planning_context: Dict[str, Any],
        max_iterations: int,
    ) -> Tuple[List[ZeroTokenResponse], List[float], List[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        ReActPlanner + MiniScorer を使った実行ループ
        
        Parameters
        ----------
        initial_request : ZeroTokenRequest
            初期リクエスト
        planning_context : Dict[str, Any]
            Planning Context
        max_iterations : int
            最大反復回数
        
        Returns
        -------
        Tuple[List[ZeroTokenResponse], List[float], List[Dict[str, Any]], Optional[Dict[str, Any]]]
            実行履歴, ステップごとの実行時間, パターン使用情報, Plan情報
        """
        history: List[ZeroTokenResponse] = []
        step_durations: List[float] = []
        pattern_usage: List[Dict[str, Any]] = []
        
        task_type = planning_context.get("task_type", "")
        target = planning_context.get("target", "")
        metadata = planning_context.get("initial_context", {})
        
        # 利用可能なMiniを取得
        available_minis = list(self.mini_configs.keys())
        
        # Good Pattern を取得
        patterns = []
        if self._pattern_registry:
            patterns = self._pattern_registry.get_good_patterns()
        
        # 過去のループを取得(MiniScorer用)
        loops = []
        if self._loop_logger:
            loops = self._loop_logger.get_recent_loops(limit=100)
        
        # Experience Scores を取得
        experience_scores = {}
        if self._experience_scorer:
            for mini_name in available_minis:
                mini_exp = self._experience_scorer.get_mini_experience(mini_name, loops)
                experience_scores[mini_name] = mini_exp.get("total_experience", 0.0)
        
        # ReActPlanner で計画を生成
        plan = self._react_planner.plan(
            task_type=task_type,
            target=target,
            metadata=metadata,
            available_minis=available_minis,
            patterns=patterns,
            strategy_map=None,  # 後で統合可能
        )
        
        logger.info(f"[ZeroTokenRouter] Plan generated: {len(plan.steps)} steps, confidence={plan.confidence:.2f}")
        
        # 共有コンテキスト
        shared_context = planning_context.copy()
        
        # 計画に従ってステップを実行
        for step in plan.steps_in_order():
            if len(history) >= max_iterations:
                break
            
            logger.info(f"[ZeroTokenRouter] Executing step: {step.id} - {step.subtask}")
            
            # 候補Miniを取得
            candidate_minis = step.candidates if step.candidates else available_minis
            
            # MiniScorer でスコアリング
            scored = []
            if self._mini_scorer:
                scored = self._mini_scorer.rank_minis(
                    task_type=task_type,
                    task_metadata=metadata,
                    available_minis=candidate_minis,
                    loops=loops,
                    patterns=patterns,
                    experience_scores=experience_scores,
                    step=step,
                    context=shared_context,
                )
            else:
                # MiniScorer がない場合は候補をそのまま使用
                scored = [{"mini_name": m, "score": 0.5} for m in candidate_minis]
            
            # 最適なMiniを選択
            if scored:
                best_mini = scored[0]["mini_name"]
            else:
                best_mini = candidate_minis[0] if candidate_minis else available_minis[0]
            
            # Mini を実行(Self-Correct 付き)
            step_start_time = time.time()
            result = self._execute_mini_with_self_correct(
                best_mini,
                step,
                shared_context,
            )
            step_duration_ms = (time.time() - step_start_time) * 1000
            step_durations.append(step_duration_ms)
            
            # レスポンスを構築
            response = ZeroTokenResponse(
                result=result.get("status", "ok"),
                next=result.get("next", "done"),
                confidence=result.get("confidence", 1.0),
                data=result.get("data"),
            )
            history.append(response)
            
            # 共有コンテキストを更新
            shared_context = self._update_shared_context(shared_context, step, result)
            
            # パターン使用情報を記録
            pattern_usage.append({
                "pattern_applied": False,
                "step_id": step.id,
            })
            
            # 終了条件
            if response.next == "done" or response.result == "error":
                break
        
        # Plan情報を返す
        plan_info = {
            "plan_id": plan.id,
            "plan_confidence": plan.confidence,
            "plan_steps": len(plan.steps),
            "executed_steps": len(history),
        }
        
        return history, step_durations, pattern_usage, plan_info
    
    def _execute_loop_with_gflownet(
        self,
        initial_request: ZeroTokenRequest,
        planning_context: Dict[str, Any],
        max_iterations: int,
    ) -> Tuple[List[ZeroTokenResponse], List[float], List[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """
        GFlowNet Explorer を使用してループを実行(NoStall OS統合版)
        
        Parameters
        ----------
        initial_request : ZeroTokenRequest
            初期リクエスト
        planning_context : Dict[str, Any]
            Planning Context
        max_iterations : int
            最大反復回数
        
        Returns
        -------
        Tuple[List[ZeroTokenResponse], List[float], List[Dict[str, Any]], Optional[Dict[str, Any]]]
            実行履歴, ステップごとの実行時間, パターン使用情報, Plan情報
        """
        logger.info("[ZeroTokenRouter] Executing loop with GFlowNet Explorer (NoStall OS integrated)")
        
        task_type = planning_context.get("task_type", initial_request.intent)
        target = planning_context.get("target", "")
        metadata = planning_context.get("initial_context", {})
        
        # GFlowNet Explorer で探索を実行
        branches = self._gflownet_explorer.explore(
            initial_request=initial_request,
            planning_context=planning_context,
            max_iterations=max_iterations,
        )
        
        # 最良のブランチを選択
        if branches:
            best_branch = max(branches, key=lambda b: b.score)
            logger.info(f"[ZeroTokenRouter] Best branch selected: score={best_branch.score:.2f}")
            
            # 最良のブランチの結果を返す
            history = best_branch.history
            step_durations = best_branch.step_durations
            pattern_usage = best_branch.pattern_usage
            
            # Plan情報を構築
            plan_info = {
                "exploration_mode": "gflownet",
                "num_branches": len(branches),
                "best_branch_score": best_branch.score,
            }
            
            return history, step_durations, pattern_usage, plan_info
        else:
            # 探索が失敗した場合は通常のループにフォールバック
            logger.warning("[ZeroTokenRouter] GFlowNet exploration failed, falling back to normal loop")
            return self._execute_loop_with_planning(
                initial_request,
                planning_context,
                max_iterations,
            )
    
    def _execute_mini_with_self_correct(
        self,
        mini_name: str,
        step: Any,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Mini を実行(Self-Correct 付き)
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        step : Any
            計画ステップ
        context : Dict[str, Any]
            共有コンテキスト
        
        Returns
        -------
        Dict[str, Any]
            実行結果(self_check 情報を含む)
        """
        # Mini の設定を取得
        mini_config = self.mini_configs.get(mini_name)
        if not mini_config:
            return {
                "status": "error",
                "error": f"Mini '{mini_name}' not found",
                "self_check": {"ok": False, "reason": "mini_not_found"},
            }
        
        # Mini のエンドポイントを取得
        mini_url = mini_config.get("url", "")
        if not mini_url:
            return {
                "status": "error",
                "error": f"Mini '{mini_name}' has no URL",
                "self_check": {"ok": False, "reason": "no_url"},
            }
        
        # リクエストを構築
        request = ZeroTokenRequest(
            op=step.operation,
            intent=step.subtask,
            args=step.args or {},
            mode="zero_token",
        )
        
        # Mini にリクエストを送信
        try:
            response = self.dispatch(request)
            
            # Self-Check 情報を抽出
            self_check = {"ok": True}
            if response.data and "self_check" in response.data:
                self_check = response.data["self_check"]
            
            # 結果を構築
            result = {
                "status": response.result,
                "next": response.next,
                "confidence": response.confidence,
                "data": response.data,
                "self_check": self_check,
            }
            
            # Self-Check 情報があれば追加
            if response.data and "self_check" in response.data:
                result["self_check"].update(response.data["self_check"])
            
            return result
        except Exception as e:
            logger.error(f"[ZeroTokenRouter] Mini execution failed: {e}")
            return {
                "status": "error",
                "error": str(e),
                "self_check": {"ok": False, "reason": str(e)},
            }
    
    def _update_pattern_and_experience(
        self,
        mini_name: str,
        step: Any,
        result: Dict[str, Any],
        planning_context: Dict[str, Any],
    ) -> None:
        """
        Pattern / Experience / Logs を更新
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        step : Any
            計画ステップ
        result : Dict[str, Any]
            実行結果
        planning_context : Dict[str, Any]
            Planning Context
        """
        # Pattern Registry への反映は後で実装
        # Experience Scorer への反映も後で実装
        # ここではログのみ記録
        
        if self._loop_logger:
            try:
                # 簡易的なログ記録(詳細は後で実装)
                pass
            except Exception as e:
                logger.warning(f"[ZeroTokenRouter] Failed to update logs: {e}")
    
    def _update_shared_context(
        self,
        shared_context: Dict[str, Any],
        step: Any,
        result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        共有コンテキストを更新
        
        Parameters
        ----------
        shared_context : Dict[str, Any]
            現在の共有コンテキスト
        step : Any
            実行したステップ
        result : Dict[str, Any]
            実行結果
        
        Returns
        -------
        Dict[str, Any]
            更新された共有コンテキスト
        """
        # 実行結果をコンテキストに追加
        updated_context = shared_context.copy()
        
        # ステップの結果を記録
        if "step_results" not in updated_context:
            updated_context["step_results"] = []
        
        updated_context["step_results"].append({
            "step_id": step.id,
            "mini": step.mini_candidate if hasattr(step, 'mini_candidate') else None,
            "result": result,
        })
        
        # 出力データをコンテキストにマージ
        if result.get("data"):
            if "accumulated_output" not in updated_context:
                updated_context["accumulated_output"] = {}
            updated_context["accumulated_output"].update(result.get("data", {}))
        
        return updated_context
