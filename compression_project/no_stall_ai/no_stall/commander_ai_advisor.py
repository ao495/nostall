"""
commander_ai_advisor.py
Commander AI Advisor - NoStall の意思決定エンジン

AIナースの解析結果とポリシーを元に、各Miniに対する最適な処置を判断する。
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

logger = logging.getLogger("commander_ai_advisor")


class ActionPlan:
    """
    処置計画（action_plan）のデータクラス。
    
    action_type の種類:
    - "restart": 再起動を実行
    - "observe": 様子見（何もしない）
    - "cleanup": ポート掃除のみ
    - "intensive": 重点監視モードに移行
    - "preventive_restart": 事前再起動（予兆検知）
    """
    
    def __init__(
        self,
        mini_name: str,
        action_type: str,
        priority: str = "medium",
        reason: str = "",
        confidence: float = 0.5,
    ):
        self.mini_name = mini_name
        self.action_type = action_type
        self.priority = priority  # "low", "medium", "high", "critical"
        self.reason = reason
        self.confidence = confidence  # 0.0-1.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "mini_name": self.mini_name,
            "action_type": self.action_type,
            "priority": self.priority,
            "reason": self.reason,
            "confidence": self.confidence,
        }


class CommanderAIAdvisor:
    """
    Commander の AI アドバイザー。
    
    AIナースの解析結果とポリシーを元に、各Miniに対する最適な処置を判断する。
    まずは if ベースの判断ロジックで実装し、後で LLM も使えるように拡張可能。
    """
    
    def __init__(self, policy: Optional[Dict[str, Any]] = None):
        """
        Parameters
        ----------
        policy : Optional[Dict[str, Any]]
            ポリシー設定（None の場合はデフォルト判断）
        """
        self.policy = policy or {}
    
    def analyze_situation(
        self,
        mini_name: str,
        health_score: float,
        trend: Optional[Dict[str, Any]],
        recent_errors: int = 0,
        is_alive: bool = True,
        time_since_last_restart: Optional[float] = None,
    ) -> ActionPlan:
        """
        状況を分析して処置計画を返す。
        
        Parameters
        ----------
        mini_name : str
            Mini の名前
        health_score : float
            健康スコア（0-100）
        trend : Optional[Dict[str, Any]]
            悪化傾向情報（detect_degradation_trend の結果）
        recent_errors : int
            最近のエラー回数
        is_alive : bool
            現在生きているかどうか
        time_since_last_restart : Optional[float]
            最後の再起動からの経過時間（秒）
        
        Returns
        -------
        ActionPlan
            処置計画
        """
        # Mini固有のポリシーを取得
        mini_policy = self.policy.get("mini_specific", {}).get(mini_name, {})
        global_policy = self.policy.get("global", {})
        
        alert_threshold = mini_policy.get("alert_threshold", global_policy.get("alert_threshold", 60.0))
        panic_threshold = mini_policy.get("panic_threshold", global_policy.get("panic_threshold", 40.0))
        
        # ケース1: Mini が落ちている → 即座に再起動
        if not is_alive:
            return ActionPlan(
                mini_name=mini_name,
                action_type="restart",
                priority="critical",
                reason="Mini is down",
                confidence=1.0,
            )
        
        # ケース2: 健康スコアが極端に低い（panic_threshold 以下）
        if health_score < panic_threshold:
            # 悪化傾向がある場合は事前再起動
            if trend and trend.get("severity") in ("high", "medium"):
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="preventive_restart",
                    priority="high",
                    reason=f"Health score {health_score:.1f} < panic threshold {panic_threshold} with degradation trend",
                    confidence=0.9,
                )
            else:
                # 悪化傾向がない場合は重点監視
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="intensive",
                    priority="high",
                    reason=f"Health score {health_score:.1f} < panic threshold {panic_threshold}",
                    confidence=0.8,
                )
        
        # ケース3: 悪化傾向が明確（高深刻度）
        if trend and trend.get("severity") == "high":
            recent_avg = trend.get("recent_avg", 0.0)
            if recent_avg > 2.0:
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="preventive_restart",
                    priority="high",
                    reason=f"High severity degradation trend (recent_avg: {recent_avg:.2f})",
                    confidence=0.85,
                )
            else:
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="intensive",
                    priority="medium",
                    reason=f"High severity trend detected (recent_avg: {recent_avg:.2f})",
                    confidence=0.7,
                )
        
        # ケース4: 再起動直後にエラーが多発
        if time_since_last_restart and time_since_last_restart < 300:  # 5分以内
            if recent_errors >= 3:
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="intensive",
                    priority="high",
                    reason=f"Error spike after restart ({recent_errors} errors in {time_since_last_restart:.0f}s)",
                    confidence=0.9,
                )
        
        # ケース5: 健康スコアが alert_threshold 以下
        if health_score < alert_threshold:
            # 悪化傾向がある場合は重点監視 + ポート掃除
            if trend:
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="cleanup",
                    priority="medium",
                    reason=f"Health score {health_score:.1f} < alert threshold {alert_threshold} with trend",
                    confidence=0.7,
                )
            else:
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="intensive",
                    priority="medium",
                    reason=f"Health score {health_score:.1f} < alert threshold {alert_threshold}",
                    confidence=0.6,
                )
        
        # ケース6: 悪化傾向が中深刻度
        if trend and trend.get("severity") == "medium":
            recent_avg = trend.get("recent_avg", 0.0)
            previous_avg = trend.get("previous_avg", 0.0)
            
            # 前の平均の2倍以上なら事前再起動
            if previous_avg > 0 and recent_avg >= previous_avg * 2.0:
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="preventive_restart",
                    priority="medium",
                    reason=f"Medium severity trend with 2x increase (recent: {recent_avg:.2f}, previous: {previous_avg:.2f})",
                    confidence=0.75,
                )
            else:
                return ActionPlan(
                    mini_name=mini_name,
                    action_type="observe",
                    priority="low",
                    reason=f"Medium severity trend (recent_avg: {recent_avg:.2f})",
                    confidence=0.5,
                )
        
        # ケース7: 正常範囲 → 様子見
        return ActionPlan(
            mini_name=mini_name,
            action_type="observe",
            priority="low",
            reason=f"Health score {health_score:.1f} is normal",
            confidence=0.8,
        )
    
    def create_action_plan(
        self,
        mini_configs: Dict[str, Dict[str, Any]],
        health_scores: Dict[str, float],
        trends: List[Dict[str, Any]],
        analyzer_data: Optional[Dict[str, Any]] = None,
        restart_times: Optional[Dict[str, float]] = None,
        error_counts: Optional[Dict[str, int]] = None,
    ) -> Dict[str, ActionPlan]:
        """
        全Miniに対する処置計画を作成する。
        
        Parameters
        ----------
        mini_configs : Dict[str, Dict[str, Any]]
            Mini 設定辞書
        health_scores : Dict[str, float]
            Mini 別の健康スコア
        trends : List[Dict[str, Any]]
            悪化傾向のリスト
        analyzer_data : Optional[Dict[str, Any]]
            AIナースの解析結果
        restart_times : Optional[Dict[str, float]]
            Mini 別の最終再起動時刻
        error_counts : Optional[Dict[str, int]]
            Mini 別のエラー回数
        
        Returns
        -------
        Dict[str, ActionPlan]
            Mini 別の処置計画
        """
        from datetime import datetime
        current_time = datetime.now().timestamp()
        
        # 傾向をMini名でマッピング
        trend_map: Dict[str, Dict[str, Any]] = {}
        for trend in trends:
            mini_name = trend.get("mini", "")
            if mini_name:
                trend_map[mini_name] = trend
        
        action_plans: Dict[str, ActionPlan] = {}
        
        for mini_name in mini_configs.keys():
            health_score = health_scores.get(mini_name, 100.0)
            trend = trend_map.get(mini_name)
            recent_errors = error_counts.get(mini_name, 0) if error_counts else 0
            
            # 再起動からの経過時間を計算
            time_since_restart = None
            if restart_times and mini_name in restart_times:
                time_since_restart = current_time - restart_times[mini_name]
            
            # 状況を分析して処置計画を作成
            plan = self.analyze_situation(
                mini_name=mini_name,
                health_score=health_score,
                trend=trend,
                recent_errors=recent_errors,
                is_alive=True,  # 実際の死活は CommanderRecovery でチェック
                time_since_last_restart=time_since_restart,
            )
            
            action_plans[mini_name] = plan
        
        return action_plans
    
    def explain_decision(self, action_plan: ActionPlan) -> str:
        """
        判断理由を説明する（将来的に LLM で拡張可能）。
        
        Parameters
        ----------
        action_plan : ActionPlan
            処置計画
        
        Returns
        -------
        str
            判断理由の説明
        """
        return f"[AI Advisor] {action_plan.mini_name}: {action_plan.action_type} (priority: {action_plan.priority}, confidence: {action_plan.confidence:.2f}) - {action_plan.reason}"

