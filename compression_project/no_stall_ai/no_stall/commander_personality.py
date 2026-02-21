"""
commander_personality.py
Commander Personality Profiles - 人格プロファイルと投票ロジック

5種類のCommander人格を定義し、合議制での投票重み付けを実装
"""
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger("commander_personality")

# Mini名マッピング（Commander内部名 → ログ名）
# Commanderが返すtarget_miniと、逆再生ログに記録されているMini名を一致させる
MINI_NAME_MAP = {
    "clarify": "ClarifyMini",
    "pattern_detect": "PatternDetectMini",
    "patterndetect": "PatternDetectMini",
    "fix": "FixMini",
    "recovery_analyzer": "RecoveryAnalyzerMini",
    "recoveryanalyzer": "RecoveryAnalyzerMini",
    "autofix": "AutoFixMini",
    "auto_fix": "AutoFixMini",
    "check": "CheckMini",
    "generate": "GenerateMini",
    "execute": "ExecuteMini",
    "analyze": "AnalyzeMini",
    # 大文字小文字のバリエーションも対応
    "ClarifyMini": "ClarifyMini",
    "PatternDetectMini": "PatternDetectMini",
    "FixMini": "FixMini",
    "RecoveryAnalyzerMini": "RecoveryAnalyzerMini",
}


def normalize_mini_name(mini_name: Optional[str]) -> Optional[str]:
    """
    Mini名を正規化（Commander内部名 → ログ名）
    
    Parameters
    ----------
    mini_name : Optional[str]
        元のMini名
    
    Returns
    -------
    Optional[str]
        正規化されたMini名（マッピングにない場合はそのまま返す）
    """
    if not mini_name:
        return None
    return MINI_NAME_MAP.get(mini_name, mini_name)


class CommanderPersonality(Enum):
    """Commander人格タイプ"""
    STABILITY = "stability"  # 安定型
    RESEARCH = "research"  # 研究者型
    EXPLORATION = "exploration"  # 探索型
    AGGRESSIVE = "aggressive"  # 攻撃型
    SPEED = "speed"  # 高速型


@dataclass
class PersonalityWeights:
    """人格別の投票重み"""
    stability: float = 0.35
    research: float = 0.25
    speed: float = 0.15
    exploration: float = 0.15
    aggressive: float = 0.10
    
    def get_weight(self, personality: CommanderPersonality) -> float:
        """人格に対応する重みを取得"""
        weights = {
            CommanderPersonality.STABILITY: self.stability,
            CommanderPersonality.RESEARCH: self.research,
            CommanderPersonality.SPEED: self.speed,
            CommanderPersonality.EXPLORATION: self.exploration,
            CommanderPersonality.AGGRESSIVE: self.aggressive,
        }
        return weights.get(personality, 0.1)


class PersonalityRouter:
    """人格別のルーティングロジック"""
    
    @staticmethod
    def calculate_stability_weight(
        proposal: Dict[str, Any],
        stats: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        安定型の重み計算
        
        残差が低い、success_rateが高い案を優先
        """
        residual = proposal.get("residual_score", 1.0)
        success_rate = stats.get("success_rate", 0.5) if stats else 0.5
        
        # 残差が低いほど高スコア（逆数）
        residual_score = 1.0 / (residual + 0.01)
        
        # success_rateを重み付け
        weight = residual_score * (0.7 + 0.3 * success_rate)
        
        return weight
    
    @staticmethod
    def calculate_research_weight(
        proposal: Dict[str, Any],
        stats: Optional[Dict[str, Any]] = None,
        backward_replay_data: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        研究者型の重み計算
        
        逆再生ログを参照し、過去にズレが発生したMiniを避ける
        """
        # デバッグログファイルに記録
        try:
            from pathlib import Path
            import datetime
            debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
            with open(debug_log, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.datetime.now()}] [ResearchCommander] calculate_research_weight called: "
                       f"proposal_commander={proposal.get('commander')}, "
                       f"backward_replay_data={'present' if backward_replay_data else 'None'}\n")
        except Exception:
            pass
        
        residual = proposal.get("residual_score", 1.0)
        success_rate = stats.get("success_rate", 0.5) if stats else 0.5
        
        # 基本スコア（残差ベース）
        base_weight = 1.0 / (residual + 0.01)
        
        # 逆再生ログから問題のあるMiniを検出
        penalty = 0.0
        warning_count = 0
        
        if backward_replay_data:
            anomaly_minis = set(backward_replay_data.get("anomaly_minis", []))
            spike_minis = set(backward_replay_data.get("spike_minis", []))
            divergence_minis = set(backward_replay_data.get("divergence_minis", []))
            bad_pattern_minis = set(backward_replay_data.get("bad_pattern_minis", []))
            
            # 提案に含まれるMiniが問題Miniリストに含まれている場合、ペナルティ
            # routeフィールドがある場合はそれを使用、なければtarget_miniをチェック
            route = proposal.get("route", [])
            target_mini = proposal.get("target_mini")
            
            # routeからMini名を抽出
            minis_in_route = []
            if route:
                for step in route:
                    if isinstance(step, dict):
                        mini_name = step.get("mini_name") or step.get("target_mini")
                        if mini_name:
                            minis_in_route.append(mini_name)
                    elif isinstance(step, str):
                        # routeが文字列のリストの場合（例: ['check', 'clarify']）
                        # 文字列をそのままMini名として扱う
                        minis_in_route.append(step)
            
            # target_miniも追加
            if target_mini:
                minis_in_route.append(target_mini)
            
            # 重複を除去
            minis_in_route = list(set(minis_in_route))
            
            # 各Miniが問題Miniリストに含まれているかチェック（正規化後）
            for mini_name in minis_in_route:
                # Mini名を正規化（Commander内部名 → ログ名）
                normalized_mini = normalize_mini_name(mini_name)
                
                # 異常点: 高ペナルティ
                if normalized_mini in anomaly_minis:
                    penalty += 0.4
                    warning_count += 1
                    logger.info(
                        f"[ResearchCommander] Anomaly penalty applied: "
                        f"{mini_name} → {normalized_mini} (penalty=+0.4)"
                    )
                # 残差スパイク: 中ペナルティ
                if normalized_mini in spike_minis:
                    penalty += 0.3
                    warning_count += 1
                    logger.info(
                        f"[ResearchCommander] Spike penalty applied: "
                        f"{mini_name} → {normalized_mini} (penalty=+0.3)"
                    )
                # 判断分岐: 軽いペナルティ
                if normalized_mini in divergence_minis:
                    penalty += 0.15
                    warning_count += 1
                    logger.debug(
                        f"[ResearchCommander] Divergence penalty applied: "
                        f"{mini_name} → {normalized_mini} (penalty=+0.15)"
                    )
                # BADPattern: 中ペナルティ
                if normalized_mini in bad_pattern_minis:
                    penalty += 0.25
                    warning_count += 1
                    logger.info(
                        f"[ResearchCommander] BADPattern penalty applied: "
                        f"{mini_name} → {normalized_mini} (penalty=+0.25)"
                    )
            
            # デバッグ: Mini名の一致確認
            if backward_replay_data and minis_in_route:
                normalized_route = [normalize_mini_name(m) for m in minis_in_route]
                debug_msg = (
                    f"[ResearchCommander] Evaluating proposal: "
                    f"route={minis_in_route} → normalized={normalized_route}, "
                    f"anomaly_minis={list(anomaly_minis)}, "
                    f"spike_minis={list(spike_minis)}, "
                    f"bad_pattern_minis={list(bad_pattern_minis)}, "
                    f"penalty={penalty:.2f}, warnings={warning_count}"
                )
                logger.info(debug_msg)
                # デバッグログファイルにも記録
                try:
                    from pathlib import Path
                    import datetime
                    debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
                    with open(debug_log, "a", encoding="utf-8") as f:
                        f.write(f"[{datetime.datetime.now()}] {debug_msg}\n")
                except Exception:
                    pass
            
            # ペナルティは最大0.8まで（完全に除外しない）
            penalty = min(penalty, 0.8)
        
        # 重み計算: 基本スコア × (1 - ペナルティ) × success_rate重み
        # ★重要：weight変数を先に計算してからログ出力（weight未定義エラーを防ぐ）
        weight = base_weight * (1.0 - penalty) * (0.6 + 0.4 * success_rate)
        
        # ログ出力（weight計算後）
        if backward_replay_data and warning_count > 0:
            debug_msg = (
                f"[ResearchCommander] Proposal penalty applied: "
                f"warnings={warning_count}, penalty={penalty:.2f}, "
                f"base_weight={base_weight:.3f}, final_weight={weight:.3f}"
            )
            logger.info(debug_msg)
            # デバッグログファイルにも記録
            try:
                from pathlib import Path
                import datetime
                debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
                with open(debug_log, "a", encoding="utf-8") as f:
                    f.write(f"[{datetime.datetime.now()}] {debug_msg}\n")
            except Exception:
                pass
        elif backward_replay_data:
            logger.debug(
                f"[ResearchCommander] No penalty: "
                f"anomaly_minis={len(backward_replay_data.get('anomaly_minis', []))}, "
                f"spike_minis={len(backward_replay_data.get('spike_minis', []))}, "
                f"bad_pattern_minis={len(backward_replay_data.get('bad_pattern_minis', []))}"
            )
        
        return weight
    
    @staticmethod
    def calculate_exploration_weight(
        proposal: Dict[str, Any],
        stats: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        探索型の重み計算
        
        confidenceが低いMiniを逆に優先（未知領域の探索）
        """
        residual = proposal.get("residual_score", 1.0)
        confidence = proposal.get("confidence", 0.5)
        success_rate = stats.get("success_rate", 0.5) if stats else 0.5
        
        # confidenceが低いほど高スコア（探索的）
        exploration_bonus = (1.0 - confidence) * 0.5
        
        # 残差は軽視（探索重視）
        residual_score = 1.0 / (residual + 0.1)
        
        weight = residual_score * (0.5 + exploration_bonus) * (0.5 + 0.5 * success_rate)
        
        return weight
    
    @staticmethod
    def calculate_aggressive_weight(
        proposal: Dict[str, Any],
        stats: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        攻撃型の重み計算
        
        高いリスクを取るが、成功時の報酬も大きい
        """
        residual = proposal.get("residual_score", 1.0)
        confidence = proposal.get("confidence", 0.5)
        success_rate = stats.get("success_rate", 0.5) if stats else 0.5
        
        # 残差が中程度（0.2-0.4）の時に高スコア（リスクを取る）
        if 0.2 <= residual <= 0.4:
            risk_bonus = 0.5
        else:
            risk_bonus = 0.0
        
        # confidenceが高い場合のボーナス
        confidence_bonus = confidence * 0.3
        
        weight = (1.0 / (residual + 0.05)) * (1.0 + risk_bonus + confidence_bonus) * success_rate
        
        return weight
    
    @staticmethod
    def calculate_speed_weight(
        proposal: Dict[str, Any],
        stats: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        高速型の重み計算
        
        計算量が少ない、推論時間が短いMiniを優先
        """
        residual = proposal.get("residual_score", 1.0)
        latency = proposal.get("latency_ms", 1000.0)  # ミリ秒
        success_rate = stats.get("success_rate", 0.5) if stats else 0.5
        
        # レイテンシが低いほど高スコア
        latency_score = 1.0 / (latency / 1000.0 + 0.1)
        
        # 残差は軽視（速度重視）
        residual_score = 1.0 / (residual + 0.1)
        
        weight = latency_score * residual_score * (0.6 + 0.4 * success_rate)
        
        return weight


class PersonalityVotingEngine:
    """人格別投票エンジン"""
    
    def __init__(self, weights: Optional[PersonalityWeights] = None):
        self.weights = weights or PersonalityWeights()
        self.router = PersonalityRouter()
    
    def calculate_personality_weight(
        self,
        personality: CommanderPersonality,
        proposal: Dict[str, Any],
        stats: Optional[Dict[str, Any]] = None,
        backward_replay_data: Optional[Dict[str, Any]] = None
    ) -> float:
        """
        人格別の重みを計算
        
        Parameters
        ----------
        personality : CommanderPersonality
            人格タイプ
        proposal : Dict[str, Any]
            提案データ（residual_score, confidence, route等）
        stats : Optional[Dict[str, Any]]
            Commander統計（success_rate, elo等）
        backward_replay_data : Optional[Dict[str, Any]]
            逆再生ログデータ（anomaly_minis, spike_minis等）
        
        Returns
        -------
        float
            人格別の重みスコア
        """
        # デバッグログファイルに記録
        try:
            from pathlib import Path
            import datetime
            debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
            with open(debug_log, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.datetime.now()}] [PersonalityVoting] calculate_weight called: "
                       f"personality={personality}, "
                       f"proposal_commander={proposal.get('commander')}, "
                       f"backward_replay_data={'present' if backward_replay_data else 'None'}\n")
        except Exception:
            pass
        
        if personality == CommanderPersonality.STABILITY:
            weight = self.router.calculate_stability_weight(proposal, stats)
        elif personality == CommanderPersonality.RESEARCH:
            weight = self.router.calculate_research_weight(proposal, stats, backward_replay_data)
            # デバッグログファイルに記録
            try:
                from pathlib import Path
                import datetime
                debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
                with open(debug_log, "a", encoding="utf-8") as f:
                    f.write(f"[{datetime.datetime.now()}] [PersonalityVoting] RESEARCH weight calculated: {weight:.3f}\n")
            except Exception:
                pass
        elif personality == CommanderPersonality.EXPLORATION:
            weight = self.router.calculate_exploration_weight(proposal, stats)
        elif personality == CommanderPersonality.AGGRESSIVE:
            weight = self.router.calculate_aggressive_weight(proposal, stats)
        elif personality == CommanderPersonality.SPEED:
            weight = self.router.calculate_speed_weight(proposal, stats)
        else:
            weight = 1.0 / (proposal.get("residual_score", 1.0) + 0.01)
        
        return weight
    
    def vote(
        self,
        proposals: List[Dict[str, Any]],
        personalities: List[CommanderPersonality],
        stats_map: Optional[Dict[str, Dict[str, Any]]] = None,
        backward_replay_data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        合議制投票を実行
        
        Parameters
        ----------
        proposals : List[Dict[str, Any]]
            各Commanderの提案リスト
        personalities : List[CommanderPersonality]
            各Commanderの人格リスト（proposalsと同じ順序）
        stats_map : Optional[Dict[str, Dict[str, Any]]]
            Commander名をキーとした統計データ
        backward_replay_data : Optional[Dict[str, Any]]
            逆再生ログデータ
        
        Returns
        -------
        Dict[str, Any]
            投票結果（winner, scores, details）
        """
        if len(proposals) != len(personalities):
            raise ValueError("proposals and personalities must have the same length")
        
        # デバッグログファイルに記録
        try:
            from pathlib import Path
            import datetime
            debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
            with open(debug_log, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.datetime.now()}] [PersonalityVoting] vote() called: "
                       f"proposals_count={len(proposals)}, "
                       f"personalities={[p.value for p in personalities]}, "
                       f"backward_replay_data={'present' if backward_replay_data else 'None'}\n")
        except Exception:
            pass
        
        # 各提案のスコアを計算
        scores = {}
        details = {}
        
        for i, (proposal, personality) in enumerate(zip(proposals, personalities)):
            commander_name = proposal.get("commander", f"Commander_{i}")
            stats = stats_map.get(commander_name) if stats_map else None
            
            # デバッグログファイルに記録
            try:
                from pathlib import Path
                import datetime
                debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
                with open(debug_log, "a", encoding="utf-8") as f:
                    f.write(f"[{datetime.datetime.now()}] [PersonalityVoting] Processing commander={commander_name}, "
                           f"personality={personality.value}, "
                           f"target_mini={proposal.get('target_mini')}, "
                           f"route_length={len(proposal.get('route', []))}\n")
            except Exception:
                pass
            
            # 人格別の重みを計算
            personality_weight = self.calculate_personality_weight(
                personality, proposal, stats, backward_replay_data
            )
            
            # デバッグログファイルに記録
            try:
                from pathlib import Path
                import datetime
                debug_log = Path(__file__).parent.parent / "logs" / "multi_commander_debug.log"
                with open(debug_log, "a", encoding="utf-8") as f:
                    f.write(f"[{datetime.datetime.now()}] [PersonalityVoting] Commander {commander_name}: "
                           f"personality_weight={personality_weight:.3f}\n")
            except Exception:
                pass
            
            # 投票重みを適用
            vote_weight = self.weights.get_weight(personality)
            
            # 最終スコア = 人格重み × 投票重み
            final_score = personality_weight * vote_weight
            
            scores[commander_name] = final_score
            details[commander_name] = {
                "personality": personality.value,
                "personality_weight": personality_weight,
                "vote_weight": vote_weight,
                "final_score": final_score,
                "residual": proposal.get("residual_score"),
                "confidence": proposal.get("confidence"),
            }
        
        # 最高スコアのCommanderを選択
        winner = max(scores.items(), key=lambda x: x[1])[0]
        
        return {
            "winner": winner,
            "scores": scores,
            "details": details,
            "total_votes": len(proposals)
        }

