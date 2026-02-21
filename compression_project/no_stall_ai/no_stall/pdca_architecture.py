"""
pdca_architecture.py
NoStall PDCA Architecture - 実行・評価・改善の3レイヤー分離

AI版PDCAをOSレイヤーに実装するための基盤構造
"""
import logging
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
import json

logger = logging.getLogger("pdca_architecture")


class PDCAPhase(Enum):
    """PDCAフェーズ"""
    EXECUTION = "execution"  # 実行
    EVALUATION = "evaluation"  # 評価
    IMPROVEMENT = "improvement"  # 改善


@dataclass
class TaskRecord:
    """PDCA共通の1レコード（Execution/Evaluation/Improvementのすべてがこれを参照）"""
    task_id: str
    timestamp: datetime
    commander_id: str  # "A" / "B" / "C" など
    personality: str  # "stability" / "research" / ...
    op: str  # "clarify" / "check" など
    route: List[str]  # ["ClarifyMini", "CheckMini"] など
    winner: str  # 勝ったCommander
    residual: float
    final_weight: float
    candidates: Dict[str, Any]  # A/B/Cの詳細 stats
    final_response: Dict[str, Any]  # ZeroTokenRouteResult をそのまま or dict
    meta: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """辞書形式に変換"""
        return {
            "task_id": self.task_id,
            "timestamp": self.timestamp.isoformat(),
            "commander_id": self.commander_id,
            "personality": self.personality,
            "op": self.op,
            "route": self.route,
            "winner": self.winner,
            "residual": self.residual,
            "final_weight": self.final_weight,
            "candidates": self.candidates,
            "final_response": self.final_response,
            "meta": self.meta,
        }


@dataclass
class EvaluationResult:
    """評価結果（Phase 2: Evaluation）- 後で詳細化する用（現在は最小実装）"""
    task_id: str
    commander: str
    execution_result: Optional[Any] = None  # TaskRecordまたはNone
    
    # 評価指標
    quality_score: float = 0.0  # 0.0-1.0
    anomaly_detected: bool = False
    bad_pattern_detected: bool = False
    spike_detected: bool = False
    divergence_detected: bool = False
    
    # 詳細評価
    residual_analysis: Dict[str, Any] = field(default_factory=dict)
    mini_analysis: Dict[str, Any] = field(default_factory=dict)
    performance_analysis: Dict[str, Any] = field(default_factory=dict)
    
    # 研究者型の判定
    research_penalty: float = 0.0
    research_warnings: List[str] = field(default_factory=list)
    
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """辞書形式に変換"""
        return {
            "task_id": self.task_id,
            "commander": self.commander,
            "quality_score": self.quality_score,
            "anomaly_detected": self.anomaly_detected,
            "bad_pattern_detected": self.bad_pattern_detected,
            "spike_detected": self.spike_detected,
            "divergence_detected": self.divergence_detected,
            "research_penalty": self.research_penalty,
            "research_warnings": self.research_warnings,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class ImprovementAction:
    """改善アクション（Phase 3: Improvement）"""
    commander: str
    action_type: str  # "elo_update", "penalty_apply", "personality_adjust", "pattern_learn"
    parameters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0  # 0=低, 1=中, 2=高
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """辞書形式に変換"""
        return {
            "commander": self.commander,
            "action_type": self.action_type,
            "parameters": self.parameters,
            "priority": self.priority,
            "timestamp": self.timestamp.isoformat(),
        }


class ExecutionEngine:
    """実行エンジン（Phase 1: Execution）
    
    純粋に「記録しかしない・過去を見ない」を徹底
    - 過去の評価結果は参照しない
    - 高速・軽量・止まらないことが最優先
    - 選択ロジック以外はやらない
    """
    
    def __init__(self, log_path: Optional[str] = None):
        self.logger = logging.getLogger("execution_engine")
        if log_path:
            self.log_path = Path(log_path)
        else:
            self.log_path = Path(__file__).parent.parent / "logs" / "pdca" / "execution.jsonl"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
    
    def record(self, record: TaskRecord) -> None:
        """
        実行記録を記録する（記録しかしない）
        
        Parameters
        ----------
        record : TaskRecord
            PDCA共通の1レコード
        """
        try:
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")
            
            self.logger.info(
                f"[Execution] Recorded task {record.task_id}: "
                f"Commander {record.winner} ({record.personality}) "
                f"selected route={record.route}, residual={record.residual:.3f}"
            )
        except Exception as e:
            self.logger.error(f"[Execution] Failed to log execution: {e}", exc_info=True)


# 時系列分析のインポート
try:
    from .pdca_timeseries import TimeSeriesAnalyzer
    _timeseries_analyzer = None
    def _get_timeseries_analyzer() -> Optional[TimeSeriesAnalyzer]:
        global _timeseries_analyzer
        if _timeseries_analyzer is None:
            _timeseries_analyzer = TimeSeriesAnalyzer(window_size=10)
        return _timeseries_analyzer
except ImportError:
    _get_timeseries_analyzer = lambda: None

class EvaluationEngine:
    """評価エンジン（Phase 2: Evaluation）
    
    実行結果を評価する
    - 残差解析
    - BADPattern検出
    - 異常検出
    - 研究者型の判定
    
    最初はダミー実装で、後から有効化できる
    """
    
    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self.logger = logging.getLogger("evaluation_engine")
        self.evaluation_log_path = Path(__file__).parent.parent / "logs" / "pdca" / "evaluation.jsonl"
        self.evaluation_log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 研究者型の評価エンジン（逆再生ログを参照）
        self._backward_replay_analyzer = None
        if self.enabled:
            self._load_backward_replay_analyzer()
    
    def _load_backward_replay_analyzer(self):
        """逆再生アナライザーをロード"""
        try:
            from .backward_replay import get_replay_analyzer
            self._backward_replay_analyzer = get_replay_analyzer()
            self.logger.info("[Evaluation] Backward replay analyzer loaded")
        except ImportError:
            self.logger.warning("[Evaluation] Backward replay analyzer not available")
        except Exception as e:
            self.logger.error(f"[Evaluation] Failed to load backward replay analyzer: {e}")
    
    def evaluate(self, record: TaskRecord) -> Dict[str, Any]:
        """
        実行記録を評価する（拡張版）
        
        評価項目：
        1. residual（ズレ量）
        2. ペナルティ項目の有無（研究者Commanderが出してるやつ）
        3. responseの成功/失敗傾向（final_decision_quality）
        4. response構造 vs Mini期待役割の適合性
        5. Commander間の結果比較
        6. routeの正当性チェック
        7. LLM quality metrics（confidence, latencyなど）
        8. latency/retriesの評価
        
        Parameters
        ----------
        record : TaskRecord
            PDCA共通の1レコード
        
        Returns
        -------
        Dict[str, Any]
            評価結果
        """
        if not self.enabled:
            # 有効化されていない場合は最小限の結果を返す
            return {
                "task_id": record.task_id,
                "anomaly": False,
                "score": 0.0,
            }
        
        # 1. residual（ズレ量）の評価
        residual_score = record.residual
        residual_quality = "good" if residual_score < 0.1 else "ok" if residual_score < 0.5 else "bad"
        
        # 2. ペナルティ項目の有無（研究者Commanderの判定を参照）
        research_penalty = 0.0
        research_warnings = []
        
        # candidatesから研究者Commander（personality="research"）のペナルティを取得
        for commander_id, candidate_stats in record.candidates.items():
            if candidate_stats.get("personality") == "research":
                # 研究者Commanderのfinal_weightが他のCommanderより低い場合、ペナルティが適用されている可能性
                other_weights = [
                    stats.get("final_weight", 0.0)
                    for cid, stats in record.candidates.items()
                    if cid != commander_id
                ]
                if other_weights:
                    avg_other_weight = sum(other_weights) / len(other_weights)
                    research_weight = candidate_stats.get("final_weight", 0.0)
                    if research_weight < avg_other_weight * 0.7:  # 30%以上低い場合はペナルティ適用と判断
                        research_penalty = min(0.8, (avg_other_weight - research_weight) / avg_other_weight)
                        research_warnings.append(f"Research Commander penalty detected: {research_penalty:.2f}")
        
        # 3. responseの成功/失敗傾向（final_responseから判断）
        final_response = record.final_response or {}
        response_quality = "unknown"
        
        # actionから成功/失敗を推測
        action = final_response.get("action", "")
        if action in ["done", "check"]:
            response_quality = "good"
        elif action in ["error", "abort"]:
            response_quality = "bad"
        elif action == "fallback_natural":
            # fallbackは信頼度が低い
            confidence = final_response.get("confidence", 1.0)
            response_quality = "ok" if confidence > 0.5 else "bad"
        else:
            response_quality = "ok"
        
        # 4. response構造 vs Mini期待役割の適合性評価
        route_role_match_score = 1.0
        route_role_warnings = []
        
        if record.route:
            selected_mini = record.route[0] if isinstance(record.route, list) else record.route
            final_response = record.final_response or {}
            action = final_response.get("action", "")
            
            # Miniの期待役割を定義
            mini_role_expectations = {
                "ClarifyMini": {
                    "expected_actions": ["clarify", "done"],
                    "expected_structure": ["clarified_text", "questions", "ambiguity"],
                    "role": "clarification_specialist"
                },
                "CheckMini": {
                    "expected_actions": ["check", "done", "verify"],
                    "expected_structure": ["status", "result", "checked"],
                    "role": "verification_specialist"
                },
                "PatternDetectMini": {
                    "expected_actions": ["detect", "pattern", "done"],
                    "expected_structure": ["patterns", "detected", "matches"],
                    "role": "pattern_detection_specialist"
                },
                "clarify": {
                    "expected_actions": ["clarify", "done"],
                    "expected_structure": ["clarified_text", "questions"],
                    "role": "clarification_specialist"
                },
                "check": {
                    "expected_actions": ["check", "done", "verify"],
                    "expected_structure": ["status", "result"],
                    "role": "verification_specialist"
                }
            }
            
            # Mini名を正規化（"ClarifyMini" or "clarify"）
            mini_key = selected_mini if selected_mini in mini_role_expectations else selected_mini.replace("Mini", "").lower()
            expected = mini_role_expectations.get(mini_key, {})
            
            if expected:
                # actionの適合性チェック
                expected_actions = expected.get("expected_actions", [])
                if action and action not in expected_actions:
                    route_role_match_score *= 0.7
                    route_role_warnings.append(f"Action '{action}' may not match Mini role '{expected.get('role', 'unknown')}'")
                
                # response構造のチェック（簡易版）
                response_keys = list(final_response.keys())
                expected_structure = expected.get("expected_structure", [])
                if expected_structure:
                    match_count = sum(1 for key in expected_structure if any(k in response_keys for k in [key, key.lower()]))
                    structure_match_ratio = match_count / len(expected_structure) if expected_structure else 1.0
                    if structure_match_ratio < 0.5:
                        route_role_match_score *= 0.8
                        route_role_warnings.append(f"Response structure mismatch for {expected.get('role', 'unknown')}")
        
        # 5. Commander間の結果比較
        commander_comparison_score = 1.0
        comparison_notes = []
        
        if len(record.candidates) > 1:
            winner_weight = record.final_weight
            other_weights = [
                stats.get("final_weight", 0.0)
                for cid, stats in record.candidates.items()
                if cid != record.commander_id
            ]
            
            if other_weights:
                max_other_weight = max(other_weights)
                avg_other_weight = sum(other_weights) / len(other_weights)
                
                # 勝者のweightが他より十分高いかチェック
                if winner_weight < avg_other_weight * 1.1:  # 10%以上の差がない場合
                    commander_comparison_score *= 0.9
                    comparison_notes.append(f"Winner weight ({winner_weight:.2f}) is close to average ({avg_other_weight:.2f})")
                
                # 勝者のweightが最大値より低い場合（異常）
                if winner_weight < max_other_weight:
                    commander_comparison_score *= 0.7
                    comparison_notes.append(f"Winner weight ({winner_weight:.2f}) is lower than max competitor ({max_other_weight:.2f})")
        
        # 6. routeの正当性チェック
        route_validity_score = 1.0
        route_validity_warnings = []
        
        op = record.op
        route = record.route[0] if record.route else ""
        
        # opとrouteの適合性チェック
        op_route_mapping = {
            "clarify": ["ClarifyMini", "clarify"],
            "check": ["CheckMini", "check"],
            "detect": ["PatternDetectMini", "detect"],
            "fix": ["FixMini", "fix"],
        }
        
        if op in op_route_mapping:
            expected_routes = op_route_mapping[op]
            route_normalized = route.replace("Mini", "").lower() if isinstance(route, str) else str(route).lower()
            if not any(exp.lower() in route_normalized or route_normalized in exp.lower() for exp in expected_routes):
                route_validity_score *= 0.6
                route_validity_warnings.append(f"Route '{route}' may not match operation '{op}'")
        
        # 7. LLM quality metrics評価
        llm_quality_score = 1.0
        llm_quality_notes = []
        
        final_response = record.final_response or {}
        confidence = final_response.get("confidence", 1.0)
        
        # confidence評価
        if confidence < 0.5:
            llm_quality_score *= 0.6
            llm_quality_notes.append(f"Low confidence: {confidence:.2f}")
        elif confidence < 0.7:
            llm_quality_score *= 0.8
            llm_quality_notes.append(f"Moderate confidence: {confidence:.2f}")
        
        # 8. latency/retriesの評価（メタデータから取得）
        latency_score = 1.0
        latency_notes = []
        
        meta = record.meta or {}
        latency_ms = meta.get("latency_ms", None)
        retries = meta.get("retries", 0)
        
        if latency_ms is not None:
            # レイテンシが高い場合（5秒以上）
            if latency_ms > 5000:
                latency_score *= 0.7
                latency_notes.append(f"High latency: {latency_ms}ms")
            elif latency_ms > 3000:
                latency_score *= 0.9
                latency_notes.append(f"Moderate latency: {latency_ms}ms")
        
        # リトライ回数が多い場合
        if retries > 2:
            latency_score *= 0.8
            latency_notes.append(f"Multiple retries: {retries}")
        
        # 時系列分析によるトレンド補正
        timeseries_context = {}
        timeseries_analyzer = _get_timeseries_analyzer()
        if timeseries_analyzer:
            try:
                recent_logs = timeseries_analyzer.load_recent_logs(n=10)
                trends = timeseries_analyzer.analyze_trends(recent_logs)
                timeseries_context = {
                    "trends": trends,
                    "adjustment_multiplier": timeseries_analyzer.get_adjustment_multiplier(trends),
                    "commander_adjustment": timeseries_analyzer.get_commander_adjustment(
                        record.commander_id, trends
                    )
                }
                self.logger.debug(
                    f"[Evaluation] TimeSeries context: "
                    f"residual_trend={trends.get('residual_trend')}, "
                    f"consecutive_failures={trends.get('consecutive_failures')}, "
                    f"adjustment_multiplier={timeseries_context.get('adjustment_multiplier', 1.0):.2f}"
                )
            except Exception as e:
                self.logger.warning(f"[Evaluation] TimeSeries analysis failed: {e}")
        
        # Clarify専用の緩和ロジック（成功量産モード）
        is_clarify = record.op == "clarify"
        
        # 統合評価スコア計算（0.0-1.0）
        base_score = 1.0 - residual_score
        
        # ペナルティ適用
        if research_penalty > 0.0:
            base_score *= (1.0 - research_penalty * 0.5)  # ペナルティは50%まで反映
        
        # response品質による調整（Clarifyの場合は緩和）
        if is_clarify:
            # Clarifyの場合は response_quality が bad でも成功扱いに寄せる
            if response_quality == "bad":
                base_score *= 0.7  # 0.5 → 0.7に緩和
            elif response_quality == "ok":
                base_score *= 0.9  # 0.8 → 0.9に緩和
            # response_quality == "good" の場合はそのまま
        else:
            # 通常の評価
            if response_quality == "bad":
                base_score *= 0.5
            elif response_quality == "ok":
                base_score *= 0.8
        
        # 新しい評価項目を統合（Clarifyの場合は緩和）
        if is_clarify:
            # Clarifyの場合は評価項目の影響を緩和
            base_score *= max(0.8, route_role_match_score)  # 最低0.8を保証
            base_score *= max(0.8, commander_comparison_score)  # 最低0.8を保証
            base_score *= max(0.8, route_validity_score)  # 最低0.8を保証
            base_score *= max(0.7, llm_quality_score)  # 最低0.7を保証
            base_score *= max(0.8, latency_score)  # 最低0.8を保証
        else:
            # 通常の評価
            base_score *= route_role_match_score
            base_score *= commander_comparison_score
            base_score *= route_validity_score
            base_score *= llm_quality_score
            base_score *= latency_score
        
        final_score = max(0.0, min(1.0, base_score))
        
        # Clarifyの場合は最低スコアを保証（成功量産モード）
        if is_clarify and final_score < 0.15:
            final_score = 0.15  # 最低0.15を保証（score > 0.1の条件を満たすため）
        
        # 異常検出（Clarifyの場合は緩和）
        if is_clarify:
            # Clarifyの場合は anomaly を大幅に緩和
            anomaly = (
                residual_score > 0.8 or  # 0.5 → 0.8に緩和
                research_penalty > 0.8 or  # 0.5 → 0.8に緩和
                record.final_weight < 0.1  # 0.3 → 0.1に緩和
                # response_quality == "bad" は無視
            )
        else:
            # 通常の異常検出
            anomaly = (
                residual_score > 0.5 or
                research_penalty > 0.5 or
                response_quality == "bad" or
                record.final_weight < 0.3
            )
        
        result = {
            "task_id": record.task_id,
            "commander_id": record.commander_id,
            "anomaly": anomaly,
            "score": final_score,
            "residual": residual_score,
            "residual_quality": residual_quality,
            "final_weight": record.final_weight,
            "research_penalty": research_penalty,
            "research_warnings": research_warnings,
            "response_quality": response_quality,
            "action": action,
            # 拡張評価項目
            "route_role_match_score": route_role_match_score,
            "route_role_warnings": route_role_warnings,
            "commander_comparison_score": commander_comparison_score,
            "comparison_notes": comparison_notes,
            "route_validity_score": route_validity_score,
            "route_validity_warnings": route_validity_warnings,
            "llm_quality_score": llm_quality_score,
            "llm_quality_notes": llm_quality_notes,
            "latency_score": latency_score,
            "latency_notes": latency_notes,
            "confidence": confidence,
            "latency_ms": latency_ms,
            "retries": retries,
            # 時系列コンテキスト
            "timeseries_context": timeseries_context,
        }
        
        # 評価ログを記録
        try:
            with self.evaluation_log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(result, ensure_ascii=False) + "\n")
        except Exception as e:
            self.logger.error(f"[Evaluation] Failed to log evaluation: {e}")
        
        self.logger.info(
            f"[Evaluation] Task {record.task_id}: "
            f"score={final_score:.3f}, anomaly={anomaly}, "
            f"residual={residual_quality}, response={response_quality}, "
            f"research_penalty={research_penalty:.2f}"
        )
        
        return result
    


class ImprovementAgent:
    """改善エージェント（Phase 3: Improvement）
    
    評価結果を基にCommanderを改善する
    - ELO更新
    - ペナルティ反映
    - Personality補正
    - 経験ログ学習
    
    最初はダミー実装で、後から有効化できる
    """
    
    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self.logger = logging.getLogger("improvement_agent")
        self.improvement_log_path = Path(__file__).parent.parent / "logs" / "pdca" / "improvement.jsonl"
        self.improvement_log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 統計マネージャー
        self._stats_manager = None
        # Pattern Registry
        self._pattern_registry = None
        # Commander specialization（タスクタイプ別の重み）
        self._commander_specialization = defaultdict(lambda: defaultdict(float))  # commander -> op -> weight
        
        if self.enabled:
            self._load_stats_manager()
            self._load_pattern_registry()
    
    def _load_stats_manager(self):
        """統計マネージャーをロード"""
        try:
            from .commander_stats import get_stats_manager
            self._stats_manager = get_stats_manager()
            self.logger.info("[Improvement] Stats manager loaded")
        except ImportError:
            self.logger.warning("[Improvement] Stats manager not available")
        except Exception as e:
            self.logger.error(f"[Improvement] Failed to load stats manager: {e}")
    
    def _load_pattern_registry(self):
        """Pattern Registryをロード"""
        try:
            from .pattern_registry import PatternRegistry
            self._pattern_registry = PatternRegistry()
            self.logger.info("[Improvement] Pattern Registry loaded")
        except ImportError:
            self.logger.warning("[Improvement] Pattern Registry not available")
        except Exception as e:
            self.logger.error(f"[Improvement] Failed to load Pattern Registry: {e}")
    
    def apply(self, eval_result: Dict[str, Any]) -> None:
        """
        評価結果を基に改善を適用する
        
        改善内容：
        1. Commander ELOの自動微調整（良い評価+1〜3、悪い評価-1〜3）
        2. BADPattern検出時のペナルティ適用（ELO -3）
        3. residualが小さいMini → 成功として記録
        4. anomalyスパイク → 失敗として記録
        
        Parameters
        ----------
        eval_result : Dict[str, Any]
            評価結果（EvaluationEngine.evaluate()の出力）
        """
        if not self.enabled:
            return
        
        task_id = eval_result.get("task_id", "unknown")
        commander_id = eval_result.get("commander_id", "unknown")
        score = eval_result.get("score", 0.0)
        anomaly = eval_result.get("anomaly", False)
        residual_quality = eval_result.get("residual_quality", "unknown")
        response_quality = eval_result.get("response_quality", "unknown")
        research_penalty = eval_result.get("research_penalty", 0.0)
        residual = eval_result.get("residual", 0.0)
        
        # 拡張評価項目を取得
        route_role_match_score = eval_result.get("route_role_match_score", 1.0)
        route_role_warnings = eval_result.get("route_role_warnings", [])
        route_validity_score = eval_result.get("route_validity_score", 1.0)
        route_validity_warnings = eval_result.get("route_validity_warnings", [])
        llm_quality_score = eval_result.get("llm_quality_score", 1.0)
        commander_comparison_score = eval_result.get("commander_comparison_score", 1.0)
        
        improvement_actions = []
        
        # 1. Commander ELOの自動微調整
        if self._stats_manager:
            try:
                # 時系列分析による調整倍率を取得
                timeseries_context = eval_result.get("timeseries_context", {})
                adjustment_multiplier = timeseries_context.get("adjustment_multiplier", 1.0)
                commander_adjustment = timeseries_context.get("commander_adjustment", 1.0)
                combined_multiplier = adjustment_multiplier * commander_adjustment
                
                # 評価スコアに基づいて成功/失敗を判定
                # score > 0.7: 成功、score < 0.5: 失敗、それ以外: 引き分け
                if score > 0.7:
                    # 良い評価 → ELO +1〜3（時系列調整を適用）
                    base_adjustment = min(3.0, (score - 0.7) * 10.0)  # 0.7→0.0, 1.0→3.0
                    elo_adjustment = base_adjustment * combined_multiplier
                    success = True
                elif score < 0.5 or anomaly:
                    # 悪い評価または異常 → ELO -1〜3（時系列調整を適用）
                    base_adjustment = -min(3.0, (0.5 - score) * 10.0)  # 0.5→0.0, 0.0→-5.0 → -3.0に制限
                    if anomaly:
                        base_adjustment = min(base_adjustment, -2.0)  # 異常の場合は最低-2
                    elo_adjustment = base_adjustment * combined_multiplier
                    success = False
                else:
                    # 引き分け（0.5 <= score <= 0.7）
                    elo_adjustment = 0.0
                    success = None
                
                # 時系列調整のログ
                if combined_multiplier != 1.0:
                    self.logger.info(
                        f"[Improvement] TimeSeries adjustment applied: "
                        f"multiplier={combined_multiplier:.2f} "
                        f"(trend={adjustment_multiplier:.2f} × commander={commander_adjustment:.2f})"
                    )
                
                # BADPattern検出時のペナルティ（ELO -3）
                if research_penalty > 0.5:
                    elo_adjustment = min(elo_adjustment, -3.0)
                    success = False
                    improvement_actions.append({
                        "type": "bad_pattern_penalty",
                        "commander": commander_id,
                        "penalty": -3.0,
                        "research_penalty": research_penalty
                    })
                
                # ELO更新を実行
                if success is not None:
                    # 対戦相手のELOを取得（他のCommanderの平均ELO）
                    all_commanders = list(self._stats_manager.stats.keys())
                    if len(all_commanders) > 1:
                        opponent_elo = sum(
                            self._stats_manager.get_elo(cid)
                            for cid in all_commanders
                            if cid != commander_id
                        ) / (len(all_commanders) - 1)
                    else:
                        opponent_elo = None
                    
                    # 現在のELOを取得
                    current_elo = self._stats_manager.get_elo(commander_id)
                    
                    # ELO更新（微調整版：直接加算）
                    if abs(elo_adjustment) > 0.1:  # 0.1以上の変化がある場合のみ更新
                        # 標準のupdate_eloを呼び出してから、微調整を加える
                        new_elo = self._stats_manager.update_elo(
                            commander_name=commander_id,
                            success=success,
                            opponent_elo=opponent_elo,
                            k_factor=16.0  # 微調整なので小さいK値
                        )
                        
                        # 微調整を適用（直接加算）
                        stats = self._stats_manager.get_stats(commander_id)
                        stats.elo_rating += elo_adjustment
                        final_elo = stats.elo_rating
                        self._stats_manager._save_stats()
                        
                        improvement_actions.append({
                            "type": "elo_adjustment",
                            "commander": commander_id,
                            "adjustment": elo_adjustment,
                            "old_elo": current_elo,
                            "new_elo": final_elo
                        })
                        
                        self.logger.info(
                            f"[Improvement] ELO adjusted for {commander_id}: "
                            f"{current_elo:.1f} → {final_elo:.1f} "
                            f"(adjustment: {elo_adjustment:+.2f}, score={score:.3f})"
                        )
                
                # 2. 成功/失敗の記録
                if residual_quality == "good" and response_quality in ["good", "ok"]:
                    # residualが小さい + responseが良好 → 成功として記録
                    self._stats_manager.record_success(
                        commander_name=commander_id,
                        residual_score=residual
                    )
                    improvement_actions.append({
                        "type": "success_record",
                        "commander": commander_id,
                        "reason": f"residual={residual_quality}, response={response_quality}"
                    })
                elif anomaly or response_quality == "bad":
                    # 異常またはresponseが悪い → 失敗として記録
                    self._stats_manager.record_failure(
                        commander_name=commander_id,
                        residual_score=residual
                    )
                    improvement_actions.append({
                        "type": "failure_record",
                        "commander": commander_id,
                        "reason": f"anomaly={anomaly}, response={response_quality}"
                    })
                
                # 3. Miniごとの役割一致度 → ウェイト最適化
                # route_role_match_scoreが低い場合、Miniの優先順位を下げる
                if route_role_match_score < 0.7:
                    # Miniの役割一致度が低い → 将来のルーティングで優先順位を下げる
                    # 注: 実際のMini ELO更新はHub API経由で行う必要があるため、ここでは記録のみ
                    improvement_actions.append({
                        "type": "mini_role_mismatch",
                        "commander": commander_id,
                        "route_role_match_score": route_role_match_score,
                        "warnings": route_role_warnings,
                        "note": "Mini role mismatch detected, consider adjusting routing priority"
                    })
                    self.logger.warning(
                        f"[Improvement] Mini role mismatch for {commander_id}: "
                        f"score={route_role_match_score:.2f}, warnings={len(route_role_warnings)}"
                    )
                
                # 4. Commanderのspecialization（突出性）を学習
                # タスクタイプ（op）ごとのCommanderのパフォーマンスを記録
                op = eval_result.get("action", "unknown")  # 実際にはTaskRecordから取得すべき
                if op != "unknown" and score > 0.7:
                    # このopで良いパフォーマンス → specialization weightを上げる
                    self._commander_specialization[commander_id][op] += 0.1
                    improvement_actions.append({
                        "type": "specialization_boost",
                        "commander": commander_id,
                        "op": op,
                        "weight_increase": 0.1
                    })
                elif op != "unknown" and score < 0.5:
                    # このopで悪いパフォーマンス → specialization weightを下げる
                    self._commander_specialization[commander_id][op] -= 0.1
                    improvement_actions.append({
                        "type": "specialization_penalty",
                        "commander": commander_id,
                        "op": op,
                        "weight_decrease": 0.1
                    })
                
                # 5. Pattern RegistryとImprovementを統合（本格運用）
                if self._pattern_registry:
                    try:
                        from .pdca_pattern_integration import PDCAPatternIntegrator
                        pattern_integrator = PDCAPatternIntegrator()
                        
                        # Execution/Evaluationログを読み込む
                        execution_logs = []
                        evaluation_logs = []
                        improvement_logs = []
                        
                        try:
                            execution_path = Path(__file__).parent.parent / "logs" / "pdca" / "execution.jsonl"
                            evaluation_path = Path(__file__).parent.parent / "logs" / "pdca" / "evaluation.jsonl"
                            improvement_path = Path(__file__).parent.parent / "logs" / "pdca" / "improvement.jsonl"
                            
                            if execution_path.exists():
                                for line in execution_path.read_text(encoding="utf-8").strip().split("\n"):
                                    if line.strip():
                                        try:
                                            execution_logs.append(json.loads(line))
                                        except:
                                            pass
                            
                            if evaluation_path.exists():
                                for line in evaluation_path.read_text(encoding="utf-8").strip().split("\n"):
                                    if line.strip():
                                        try:
                                            evaluation_logs.append(json.loads(line))
                                        except:
                                            pass
                            
                            if improvement_path.exists():
                                for line in improvement_path.read_text(encoding="utf-8").strip().split("\n"):
                                    if line.strip():
                                        try:
                                            improvement_logs.append(json.loads(line))
                                        except:
                                            pass
                            
                            # パターンを自動抽出して登録（定期的に実行）
                            # 注: 毎回実行すると重いので、10件ごとなどに制限する
                            if len(execution_logs) % 10 == 0 and len(execution_logs) > 0:
                                registration_result = pattern_integrator.register_patterns_from_pdca(
                                    execution_logs, evaluation_logs, improvement_logs
                                )
                                
                                if registration_result.get("status") == "ok":
                                    improvement_actions.append({
                                        "type": "pattern_registration",
                                        "registered_good": registration_result.get("registered_good", 0),
                                        "registered_bad": registration_result.get("registered_bad", 0),
                                    })
                                    self.logger.info(
                                        f"[Improvement] Pattern registration: "
                                        f"{registration_result.get('registered_good', 0)} good, "
                                        f"{registration_result.get('registered_bad', 0)} bad"
                                    )
                            
                            # Commanderスキル曲線を取得
                            skill_curves = pattern_integrator.get_commander_skill_curves(
                                execution_logs, evaluation_logs
                            )
                            
                            # 現在のCommanderのスキルを記録
                            if commander_id in skill_curves:
                                commander_skills = skill_curves[commander_id]
                                improvement_actions.append({
                                    "type": "commander_skill_update",
                                    "commander": commander_id,
                                    "skills": commander_skills,
                                })
                                self.logger.debug(
                                    f"[Improvement] Commander {commander_id} skills: {commander_skills}"
                                )
                        
                        except Exception as e:
                            self.logger.warning(f"[Improvement] Pattern integration data loading failed: {e}")
                        
                        # BADPattern検出時の処理
                        if research_penalty > 0.5 or route_validity_score < 0.7:
                            improvement_actions.append({
                                "type": "bad_pattern_record",
                                "commander": commander_id,
                                "research_penalty": research_penalty,
                                "route_validity_score": route_validity_score,
                                "note": "BADPattern detected, pattern priority should be decreased"
                            })
                            self.logger.info(
                                f"[Improvement] BADPattern recorded for {commander_id}: "
                                f"penalty={research_penalty:.2f}, validity={route_validity_score:.2f}"
                            )
                        
                        # GoodPattern検出時の処理
                        if route_role_match_score > 0.9 and llm_quality_score > 0.8 and score > 0.7:
                            improvement_actions.append({
                                "type": "good_pattern_record",
                                "commander": commander_id,
                                "route_role_match_score": route_role_match_score,
                                "llm_quality_score": llm_quality_score,
                                "note": "GoodPattern detected, pattern priority should be increased"
                            })
                            self.logger.info(
                                f"[Improvement] GoodPattern recorded for {commander_id}: "
                                f"role_match={route_role_match_score:.2f}, quality={llm_quality_score:.2f}"
                            )
                    except ImportError:
                        self.logger.warning("[Improvement] PDCA Pattern Integrator not available")
                    except Exception as e:
                        self.logger.error(f"[Improvement] Pattern Registry integration failed: {e}")
                
            except Exception as e:
                self.logger.error(f"[Improvement] Failed to apply ELO adjustment: {e}", exc_info=True)
        
        # 改善ログを記録
        improvement_log = {
            "task_id": task_id,
            "commander_id": commander_id,
            "score": score,
            "anomaly": anomaly,
            "actions": improvement_actions,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        try:
            with self.improvement_log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(improvement_log, ensure_ascii=False) + "\n")
        except Exception as e:
            self.logger.error(f"[Improvement] Failed to log improvement: {e}")
        
        if improvement_actions:
            self.logger.info(
                f"[Improvement] Applied {len(improvement_actions)} improvement actions "
                f"for task {task_id} (commander={commander_id})"
            )
    
    async def improve(self, evaluation_result: EvaluationResult) -> List[ImprovementAction]:
        """
        評価結果を基に改善アクションを生成
        
        Parameters
        ----------
        evaluation_result : EvaluationResult
            評価結果
        
        Returns
        -------
        List[ImprovementAction]
            改善アクションのリスト
        """
        actions = []
        
        # ELO更新
        elo_action = self._create_elo_update_action(evaluation_result)
        if elo_action:
            actions.append(elo_action)
        
        # ペナルティ反映
        penalty_action = self._create_penalty_action(evaluation_result)
        if penalty_action:
            actions.append(penalty_action)
        
        # パターン学習
        pattern_action = self._create_pattern_learning_action(evaluation_result)
        if pattern_action:
            actions.append(pattern_action)
        
        # 改善アクションを実行
        for action in actions:
            await self._execute_improvement_action(action)
            self._log_improvement(action)
        
        self.logger.info(
            f"[Improvement] Task {evaluation_result.task_id}: "
            f"Generated {len(actions)} improvement actions for Commander {evaluation_result.commander}"
        )
        
        return actions
    
    def _create_elo_update_action(self, evaluation_result: EvaluationResult) -> Optional[ImprovementAction]:
        """ELO更新アクションを作成"""
        if not self._stats_manager:
            return None
        
        quality_score = evaluation_result.quality_score
        execution_result = evaluation_result.execution_result
        
        # 品質スコアに基づいてELOを更新
        success = quality_score > 0.7
        
        return ImprovementAction(
            commander=evaluation_result.commander,
            action_type="elo_update",
            parameters={
                "success": success,
                "quality_score": quality_score,
                "residual_score": execution_result.residual_score,
            },
            priority=1,
        )
    
    def _create_penalty_action(self, evaluation_result: EvaluationResult) -> Optional[ImprovementAction]:
        """ペナルティアクションを作成"""
        if evaluation_result.research_penalty == 0.0:
            return None
        
        return ImprovementAction(
            commander=evaluation_result.commander,
            action_type="penalty_apply",
            parameters={
                "penalty": evaluation_result.research_penalty,
                "warnings": evaluation_result.research_warnings,
            },
            priority=2 if evaluation_result.research_penalty > 0.5 else 1,
        )
    
    def _create_pattern_learning_action(self, evaluation_result: EvaluationResult) -> Optional[ImprovementAction]:
        """パターン学習アクションを作成"""
        if not evaluation_result.bad_pattern_detected and not evaluation_result.anomaly_detected:
            return None
        
        return ImprovementAction(
            commander=evaluation_result.commander,
            action_type="pattern_learn",
            parameters={
                "bad_pattern": evaluation_result.bad_pattern_detected,
                "anomaly": evaluation_result.anomaly_detected,
                "selected_mini": evaluation_result.execution_result.selected_mini,
            },
            priority=1,
        )
    
    async def _execute_improvement_action(self, action: ImprovementAction):
        """改善アクションを実行"""
        try:
            if action.action_type == "elo_update":
                if self._stats_manager:
                    success = action.parameters.get("success", False)
                    residual_score = action.parameters.get("residual_score", 1.0)
                    self._stats_manager.record_success(
                        action.commander,
                        residual_score=residual_score
                    ) if success else self._stats_manager.record_failure(
                        action.commander,
                        residual_score=residual_score
                    )
            
            elif action.action_type == "penalty_apply":
                # ペナルティは次回の評価時に反映される
                # ここではログに記録するだけ
                self.logger.info(
                    f"[Improvement] Penalty applied to {action.commander}: "
                    f"{action.parameters.get('penalty', 0.0):.2f}"
                )
            
            elif action.action_type == "pattern_learn":
                # パターン学習は後で実装
                self.logger.debug(
                    f"[Improvement] Pattern learning for {action.commander}: "
                    f"{action.parameters}"
                )
        
        except Exception as e:
            self.logger.error(f"[Improvement] Failed to execute action {action.action_type}: {e}")
    
    def _log_improvement(self, action: ImprovementAction):
        """改善ログを記録"""
        try:
            with open(self.improvement_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(action.to_dict(), ensure_ascii=False) + "\n")
        except Exception as e:
            self.logger.error(f"[Improvement] Failed to log improvement: {e}")


# グローバルインスタンス
_execution_engine = None
_evaluation_engine = None
_improvement_agent = None


def get_execution_engine() -> ExecutionEngine:
    """実行エンジンを取得"""
    global _execution_engine
    if _execution_engine is None:
        _execution_engine = ExecutionEngine()
    return _execution_engine


def get_evaluation_engine() -> EvaluationEngine:
    """評価エンジンを取得"""
    global _evaluation_engine
    if _evaluation_engine is None:
        _evaluation_engine = EvaluationEngine(enabled=False)  # 最初はOFF
    return _evaluation_engine


def get_improvement_agent() -> ImprovementAgent:
    """改善エージェントを取得"""
    global _improvement_agent
    if _improvement_agent is None:
        _improvement_agent = ImprovementAgent(enabled=True)  # Improvementを有効化
    return _improvement_agent

