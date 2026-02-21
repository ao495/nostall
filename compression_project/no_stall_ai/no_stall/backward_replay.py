"""
backward_replay.py
Backward Replay - 判断過程の逆再生分析

NoStallが「どこで誤ったか」を自動で逆算する機能
PIDGの物理逆再生の思想を判断過程に適用
"""
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timezone
from dataclasses import dataclass, asdict

logger = logging.getLogger("backward_replay")

# ログファイルのパス
# ExperienceLoggerと同じパス計算を使用
# __file__ = no_stall/backward_replay.py
# parents[2] = no_stall_ai
_base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
EXPERIENCE_LOG_FILE = _base_dir / "logs" / "experience_curve" / "experience_log.jsonl"
REPLAY_LOG_DIR = _base_dir / "logs" / "backward_replay"
REPLAY_LOG_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class DecisionPoint:
    """判断ポイント"""
    timestamp: str
    step_index: int
    commander: str
    mini_name: Optional[str]
    residual_score: float
    confidence: float
    action: str
    next_operation: Optional[str]
    context: Dict[str, Any]


@dataclass
class ReplayAnalysis:
    """逆再生分析結果"""
    task_id: str
    anomaly_points: List[Dict[str, Any]]  # 異常点のリスト
    residual_spikes: List[Dict[str, Any]]  # 残差スパイク
    decision_divergence: List[Dict[str, Any]]  # 判断の分岐点
    root_cause: Optional[str]  # 根本原因
    recommendations: List[str]  # 改善推奨


class BackwardReplayAnalyzer:
    """逆再生分析器"""
    
    def __init__(self, log_file: Optional[Path] = None):
        # ExperienceLoggerと同じパス計算を使用
        # __file__ = no_stall/backward_replay.py
        # parents[0] = no_stall/
        # parents[1] = no_stall_ai/  ← これを使う
        if log_file is None:
            # ExperienceLoggerは experience_curve/experience_logger.py から parents[2] = no_stall_ai
            # backward_replay.py からは parents[1] = no_stall_ai
            base_dir = Path(__file__).resolve().parents[1]  # no_stall_ai
            self.log_file = base_dir / "logs" / "experience_curve" / "experience_log.jsonl"
        else:
            self.log_file = log_file
        self.replay_log_dir = REPLAY_LOG_DIR
    
    def load_task_chain(self, task_id: str) -> Optional[List[Dict[str, Any]]]:
        """
        タスクIDから判断チェーンを読み込む
        
        Parameters
        ----------
        task_id : str
            タスクID
        
        Returns
        -------
        Optional[List[Dict[str, Any]]]
            判断チェーン（時系列順）
        """
        if not self.log_file.exists():
            logger.warning(f"[BackwardReplay] Log file not found: {self.log_file}")
            return None
        
        chain = []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        entry = json.loads(line)
                        if entry.get("task_id") == task_id:
                            chain.append(entry)
                    except json.JSONDecodeError:
                        continue
            
            # 時系列順にソート
            chain.sort(key=lambda x: x.get("timestamp", ""))
            return chain if chain else None
        except Exception as e:
            logger.error(f"[BackwardReplay] Failed to load task chain: {e}")
            return None
    
    def analyze_backward(
        self,
        task_id: str,
        final_quality: Optional[str] = None
    ) -> Optional[ReplayAnalysis]:
        """
        逆再生分析を実行
        
        Parameters
        ----------
        task_id : str
            タスクID
        final_quality : Optional[str]
            最終品質（"good", "ok", "partial", "failure"）
        
        Returns
        -------
        Optional[ReplayAnalysis]
            分析結果
        """
        chain = self.load_task_chain(task_id)
        if not chain:
            logger.warning(f"[BackwardReplay] Task chain not found: {task_id}")
            return None
        
        # 最終品質が指定されていない場合は、ログから取得
        if final_quality is None:
            final_entry = chain[-1] if chain else None
            if final_entry:
                final_quality = final_entry.get("final_decision_quality")
                # final_response/response を保持（解析の補助に使用）
                final_response = final_entry.get("final_response") or final_entry.get("response")
            else:
                final_response = None
        else:
            final_response = None
        
        # 逆順に分析（最後から最初へ）
        anomaly_points = []
        residual_spikes = []
        decision_divergence = []
        
        # 前のステップの残差を保持（スパイク検出用）
        prev_residual = None
        
        for i in range(len(chain) - 1, -1, -1):
            entry = chain[i]
            
            # 各Miniの結果を分析
            per_mini = entry.get("per_mini", [])
            if per_mini:
                for mini_result in per_mini:
                    residual = mini_result.get("residual_score")
                    if residual is None:
                        continue
                    
                    # 残差スパイク検出
                    if prev_residual is not None:
                        residual_change = abs(residual - prev_residual)
                        # 相対変化率も考慮（小さい値でも相対的に大きい変化を検出）
                        relative_change = residual_change / (prev_residual + 0.01)  # ゼロ除算防止
                        if residual_change > 0.1 or relative_change > 0.5:  # 絶対0.1以上、または50%以上の相対変化
                            spike_data = {
                                "step_index": i,
                                "timestamp": entry.get("timestamp"),
                                "mini_name": mini_result.get("name"),
                                "residual": residual,
                                "prev_residual": prev_residual,
                                "change": residual_change,
                                "context": {
                                    "task": entry.get("task_summary"),
                                    "integration_strategy": entry.get("integration_strategy"),
                                }
                            }
                            # responseを含める（意味解析用）
                            if "response" in mini_result:
                                spike_data["response"] = mini_result["response"]
                            residual_spikes.append(spike_data)
                    
                    prev_residual = residual
                    
                    # 異常点検出（残差が高い、またはconfidenceが低い）
                    # 閾値を調整：residual > 0.15（正常系は0.03程度）、confidence < 0.6（正常系は0.7-0.9）
                    if residual > 0.15 or mini_result.get("confidence", 1.0) < 0.6:
                        anomaly_data = {
                            "step_index": i,
                            "timestamp": entry.get("timestamp"),
                            "mini_name": mini_result.get("name"),
                            "residual": residual,
                            "confidence": mini_result.get("confidence"),
                            "type": "high_residual" if residual > 0.5 else "low_confidence",
                            "context": {
                                "task": entry.get("task_summary"),
                                "selected": mini_result.get("selected", False),
                            }
                        }
                        # responseを含める（意味解析用）
                        if "response" in mini_result:
                            anomaly_data["response"] = mini_result["response"]
                        anomaly_points.append(anomaly_data)
            
            # 判断の分岐点検出（複数Miniが異なる判断をした場合）
            if len(per_mini) > 1:
                # 各Miniの判断（next_operation）を比較
                decisions = []
                for m in per_mini:
                    if m.get("response"):
                        resp = m["response"]
                        if isinstance(resp, dict):
                            decisions.append(resp.get("next"))
                        else:
                            decisions.append(None)
                    else:
                        decisions.append(None)
                unique_decisions = set(d for d in decisions if d)
                # confidenceの差が大きい場合も分岐とみなす
                confidences = [m.get("confidence", 0) for m in per_mini]
                confidence_diff = max(confidences) - min(confidences) if confidences else 0
                if len(unique_decisions) > 1 or confidence_diff > 0.2:
                    divergence_data = {
                        "step_index": i,
                        "timestamp": entry.get("timestamp"),
                        "decisions": list(unique_decisions),
                        "minis": [m.get("name") for m in per_mini],
                        "context": {
                            "task": entry.get("task_summary"),
                            "integration_strategy": entry.get("integration_strategy"),
                        }
                    }
                    # 各Miniのresponseを含める（意味解析用）
                    mini_responses = {}
                    for m in per_mini:
                        if "response" in m:
                            mini_responses[m.get("name")] = m["response"]
                    if mini_responses:
                        divergence_data["mini_responses"] = mini_responses
                    decision_divergence.append(divergence_data)
        
        # 根本原因の推定
        root_cause = self._identify_root_cause(
            anomaly_points,
            residual_spikes,
            decision_divergence,
            final_quality
        )
        
        # 改善推奨の生成
        recommendations = self._generate_recommendations(
            anomaly_points,
            residual_spikes,
            decision_divergence,
            root_cause
        )
        
        analysis = ReplayAnalysis(
            task_id=task_id,
            anomaly_points=anomaly_points,
            residual_spikes=residual_spikes,
            decision_divergence=decision_divergence,
            root_cause=root_cause,
            recommendations=recommendations
        )
        
        # 分析結果を保存
        self._save_analysis(analysis)
        
        return analysis
    
    def _identify_root_cause(
        self,
        anomaly_points: List[Dict[str, Any]],
        residual_spikes: List[Dict[str, Any]],
        decision_divergence: List[Dict[str, Any]],
        final_quality: Optional[str]
    ) -> Optional[str]:
        """
        根本原因を特定
        
        Parameters
        ----------
        anomaly_points : List[Dict[str, Any]]
            異常点のリスト
        residual_spikes : List[Dict[str, Any]]
            残差スパイクのリスト
        decision_divergence : List[Dict[str, Any]]
            判断分岐点のリスト
        final_quality : Optional[str]
            最終品質
        
        Returns
        -------
        Optional[str]
            根本原因の説明
        """
        if final_quality == "failure":
            # 失敗の場合、最初の異常点を根本原因とみなす
            if anomaly_points:
                first_anomaly = anomaly_points[-1]  # 逆順なので最後が最初
                return f"最初の異常点: {first_anomaly['mini_name']} で残差 {first_anomaly['residual']:.3f} が検出"
            
            if residual_spikes:
                first_spike = residual_spikes[-1]
                return f"最初の残差スパイク: {first_spike['mini_name']} で残差が {first_spike['change']:.3f} 変化"
        
        if decision_divergence:
            # 判断の分岐が複数回発生している場合
            return f"判断の分岐が {len(decision_divergence)} 回発生。Commander間の意見が一致していない"
        
        if residual_spikes:
            # 残差スパイクが複数回発生している場合
            return f"残差スパイクが {len(residual_spikes)} 回発生。判断の不安定性が高い"
        
        if anomaly_points:
            return f"異常点が {len(anomaly_points)} 個検出。Miniの返答品質に問題"
        
        return None
    
    def _generate_recommendations(
        self,
        anomaly_points: List[Dict[str, Any]],
        residual_spikes: List[Dict[str, Any]],
        decision_divergence: List[Dict[str, Any]],
        root_cause: Optional[str]
    ) -> List[str]:
        """
        改善推奨を生成
        
        Parameters
        ----------
        anomaly_points : List[Dict[str, Any]]
            異常点のリスト
        residual_spikes : List[Dict[str, Any]]
            残差スパイクのリスト
        decision_divergence : List[Dict[str, Any]]
            判断分岐点のリスト
        root_cause : Optional[str]
            根本原因
        
        Returns
        -------
        List[str]
            改善推奨のリスト
        """
        recommendations = []
        
        if residual_spikes:
            # 残差スパイクが多いMiniを特定
            mini_spikes = {}
            for spike in residual_spikes:
                mini_name = spike.get("mini_name")
                mini_spikes[mini_name] = mini_spikes.get(mini_name, 0) + 1
            
            if mini_spikes:
                worst_mini = max(mini_spikes.items(), key=lambda x: x[1])
                recommendations.append(
                    f"{worst_mini[0]} の残差スパイクが {worst_mini[1]} 回発生。"
                    f"このMiniの判断精度を改善するか、代替Miniを検討"
                )
        
        if decision_divergence:
            recommendations.append(
                f"判断の分岐が {len(decision_divergence)} 回発生。"
                f"統合戦略（integration_strategy）の見直しを検討"
            )
        
        if anomaly_points:
            high_residual_count = sum(1 for a in anomaly_points if a.get("type") == "high_residual")
            low_confidence_count = sum(1 for a in anomaly_points if a.get("type") == "low_confidence")
            
            if high_residual_count > 0:
                recommendations.append(
                    f"高残差異常が {high_residual_count} 個検出。"
                    f"Miniの判断ロジックまたは残差計算式の見直しを検討"
                )
            
            if low_confidence_count > 0:
                recommendations.append(
                    f"低信頼度異常が {low_confidence_count} 個検出。"
                    f"Miniの信頼度計算またはタスクの難易度設定を見直し"
                )
        
        if not recommendations and root_cause:
            recommendations.append(f"根本原因: {root_cause}。詳細な分析を推奨")
        
        return recommendations
    
    def _save_analysis(self, analysis: ReplayAnalysis) -> None:
        """
        分析結果を保存
        
        Parameters
        ----------
        analysis : ReplayAnalysis
            分析結果
        """
        try:
            log_file = self.replay_log_dir / f"replay_{analysis.task_id}.json"
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(asdict(analysis), f, indent=2, ensure_ascii=False)
            logger.info(f"[BackwardReplay] Analysis saved: {log_file}")
        except Exception as e:
            logger.error(f"[BackwardReplay] Failed to save analysis: {e}")
    
    def analyze_recent_tasks(
        self,
        limit: int = 10,
        quality_filter: Optional[str] = None
    ) -> List[ReplayAnalysis]:
        """
        最近のタスクを逆再生分析
        
        Parameters
        ----------
        limit : int
            分析するタスク数
        quality_filter : Optional[str]
            品質フィルタ（"good", "ok", "partial", "failure"）
        
        Returns
        -------
        List[ReplayAnalysis]
            分析結果のリスト
        """
        if not self.log_file.exists():
            return []
        
        task_ids = []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        entry = json.loads(line)
                        task_id = entry.get("task_id")
                        if not task_id:
                            continue
                        
                        # 品質フィルタ
                        if quality_filter:
                            quality = entry.get("final_decision_quality")
                            if quality != quality_filter:
                                continue
                        
                        if task_id not in task_ids:
                            task_ids.append(task_id)
                    except json.JSONDecodeError:
                        continue
            
            # 最近のタスクを取得
            recent_task_ids = task_ids[-limit:] if len(task_ids) > limit else task_ids
            
            analyses = []
            for task_id in recent_task_ids:
                analysis = self.analyze_backward(task_id)
                if analysis:
                    analyses.append(analysis)
            
            return analyses
        except Exception as e:
            logger.error(f"[BackwardReplay] Failed to analyze recent tasks: {e}")
            return []


# グローバルインスタンス
_replay_analyzer = None


def get_replay_analyzer() -> BackwardReplayAnalyzer:
    """逆再生分析器のシングルトン取得"""
    global _replay_analyzer
    if _replay_analyzer is None:
        _replay_analyzer = BackwardReplayAnalyzer()
    return _replay_analyzer

