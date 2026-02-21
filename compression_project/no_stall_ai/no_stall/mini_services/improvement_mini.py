"""
improvement_mini.py
改善提案Mini

ボトルネック解析結果に基づいて具体的な改善提案を生成するMiniサービス
- ボトルネック解析結果を受け取る
- 具体的な改善アクションを提案
- Commanderへの改善提案を生成
- 自動改善の実行計画を作成
"""

import json
from typing import Dict, List, Optional, Any
from datetime import datetime
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import logging

from ..mini_base import MiniBase

logger = logging.getLogger("improvement.mini")

app = FastAPI(title="Improvement Mini")


class ImprovementRequest(BaseModel):
    """改善提案リクエスト"""
    bottlenecks: List[Dict[str, Any]]
    current_config: Optional[Dict[str, Any]] = None
    auto_apply: bool = False


class ImprovementPlan(BaseModel):
    """改善計画"""
    improvements: List[Dict[str, Any]]
    priority: str  # high, medium, low
    estimated_impact: str  # high, medium, low
    auto_applicable: bool


class ImprovementMini(MiniBase):
    """
    改善提案Mini
    
    ボトルネック解析結果に基づいて改善提案を生成
    """
    
    def __init__(
        self,
        mini_id: str = "improvement_001",
        hub_api_url: str = "http://127.0.0.1:8100",
        heartbeat_interval: int = 10,
    ):
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "improve", "plan"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="improvement",
        )
        
        # 改善ルール
        self.improvement_rules = {
            "cpu_critical": [
                {
                    "action": "reduce_mini_count",
                    "description": "Mini数を20%削減",
                    "priority": "high",
                    "impact": "high",
                    "auto_applicable": True,
                },
                {
                    "action": "optimize_cpu_tasks",
                    "description": "CPU集約的なタスクを最適化",
                    "priority": "high",
                    "impact": "medium",
                    "auto_applicable": False,
                },
            ],
            "cpu_warning": [
                {
                    "action": "monitor_cpu",
                    "description": "CPU使用率を継続監視",
                    "priority": "medium",
                    "impact": "low",
                    "auto_applicable": True,
                },
            ],
            "memory_critical": [
                {
                    "action": "reduce_mini_count",
                    "description": "Mini数を30%削減",
                    "priority": "high",
                    "impact": "high",
                    "auto_applicable": True,
                },
                {
                    "action": "cleanup_memory",
                    "description": "メモリクリーンアップを実行",
                    "priority": "high",
                    "impact": "medium",
                    "auto_applicable": True,
                },
            ],
            "memory_warning": [
                {
                    "action": "monitor_memory",
                    "description": "メモリ使用率を継続監視",
                    "priority": "medium",
                    "impact": "low",
                    "auto_applicable": True,
                },
            ],
            "mini_communication_critical": [
                {
                    "action": "optimize_network",
                    "description": "ネットワーク設定を最適化",
                    "priority": "high",
                    "impact": "high",
                    "auto_applicable": False,
                },
                {
                    "action": "redistribute_minis",
                    "description": "Miniの配置を再分散",
                    "priority": "high",
                    "impact": "medium",
                    "auto_applicable": True,
                },
            ],
            "mini_health_critical": [
                {
                    "action": "restart_failed_minis",
                    "description": "異常なMiniを再起動",
                    "priority": "high",
                    "impact": "high",
                    "auto_applicable": True,
                },
                {
                    "action": "investigate_logs",
                    "description": "異常Miniのログを調査",
                    "priority": "high",
                    "impact": "medium",
                    "auto_applicable": False,
                },
            ],
            "mini_utilization_warning": [
                {
                    "action": "optimize_task_distribution",
                    "description": "タスクの分散方法を最適化",
                    "priority": "medium",
                    "impact": "medium",
                    "auto_applicable": True,
                },
                {
                    "action": "reduce_idle_minis",
                    "description": "アイドルMiniを削減",
                    "priority": "low",
                    "impact": "low",
                    "auto_applicable": True,
                },
            ],
        }
        
        logger.info("ImprovementMini initialized")
    
    def generate_improvements(
        self,
        bottlenecks: List[Dict[str, Any]],
        current_config: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        改善提案を生成
        
        Parameters
        ----------
        bottlenecks : List[Dict[str, Any]]
            ボトルネック解析結果
        current_config : Dict[str, Any], optional
            現在の設定
        
        Returns
        -------
        Dict[str, Any]
            改善提案
        """
        improvements = []
        
        # 各ボトルネックに対して改善提案を生成
        for bottleneck in bottlenecks:
            btype = bottleneck.get("type")
            severity = bottleneck.get("severity")
            key = f"{btype}_{severity}"
            
            if key in self.improvement_rules:
                rules = self.improvement_rules[key]
                for rule in rules:
                    improvement = {
                        "bottleneck": bottleneck,
                        "action": rule["action"],
                        "description": rule["description"],
                        "priority": rule["priority"],
                        "impact": rule["impact"],
                        "auto_applicable": rule["auto_applicable"],
                        "details": self._get_action_details(rule["action"], bottleneck, current_config),
                    }
                    improvements.append(improvement)
        
        # 優先度でソート
        priority_order = {"high": 0, "medium": 1, "low": 2}
        improvements.sort(key=lambda x: priority_order.get(x["priority"], 99))
        
        # 全体の優先度と影響を判定
        overall_priority = "high" if any(i["priority"] == "high" for i in improvements) else "medium" if improvements else "low"
        overall_impact = "high" if any(i["impact"] == "high" for i in improvements) else "medium" if improvements else "low"
        
        # 自動適用可能な改善を抽出
        auto_applicable = [i for i in improvements if i["auto_applicable"]]
        
        return {
            "improvements": improvements,
            "priority": overall_priority,
            "estimated_impact": overall_impact,
            "auto_applicable": len(auto_applicable) > 0,
            "auto_applicable_count": len(auto_applicable),
            "total_count": len(improvements),
            "timestamp": datetime.now().isoformat(),
        }
    
    def _get_action_details(
        self,
        action: str,
        bottleneck: Dict[str, Any],
        current_config: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """アクションの詳細を取得"""
        details = {
            "action_type": action,
            "target": bottleneck.get("type"),
            "current_value": bottleneck.get("value"),
            "threshold": bottleneck.get("threshold"),
        }
        
        if action == "reduce_mini_count":
            # Mini数を削減する場合の詳細
            if current_config and "mini_count" in current_config:
                current_count = current_config["mini_count"]
                if bottleneck.get("severity") == "critical":
                    reduction = int(current_count * 0.2)  # 20%削減
                else:
                    reduction = int(current_count * 0.3)  # 30%削減
                details["current_count"] = current_count
                details["recommended_count"] = current_count - reduction
                details["reduction"] = reduction
        
        elif action == "restart_failed_minis":
            # 異常なMiniを再起動する場合の詳細
            details["target_minis"] = bottleneck.get("message", "異常なMini")
        
        elif action == "optimize_task_distribution":
            # タスク分散を最適化する場合の詳細
            details["recommendation"] = "負荷の高いMiniから低いMiniへタスクを再分散"
        
        return details
    
    def create_improvement_plan(
        self,
        improvements: List[Dict[str, Any]],
        auto_apply: bool = False,
    ) -> Dict[str, Any]:
        """
        改善計画を作成
        
        Parameters
        ----------
        improvements : List[Dict[str, Any]]
            改善提案リスト
        auto_apply : bool
            自動適用するかどうか
        
        Returns
        -------
        Dict[str, Any]
            改善計画
        """
        plan = {
            "steps": [],
            "estimated_time_minutes": 0,
            "risk_level": "low",
            "rollback_plan": [],
        }
        
        # 自動適用可能な改善を優先
        auto_applicable = [i for i in improvements if i["auto_applicable"]]
        manual_required = [i for i in improvements if not i["auto_applicable"]]
        
        step_num = 1
        for improvement in auto_applicable:
            step = {
                "step": step_num,
                "action": improvement["action"],
                "description": improvement["description"],
                "priority": improvement["priority"],
                "auto_applicable": True,
                "estimated_time_minutes": 5 if improvement["priority"] == "high" else 10,
            }
            plan["steps"].append(step)
            step_num += 1
        
        for improvement in manual_required:
            step = {
                "step": step_num,
                "action": improvement["action"],
                "description": improvement["description"],
                "priority": improvement["priority"],
                "auto_applicable": False,
                "estimated_time_minutes": 15,
            }
            plan["steps"].append(step)
            step_num += 1
        
        # 推定時間を計算
        plan["estimated_time_minutes"] = sum(s["estimated_time_minutes"] for s in plan["steps"])
        
        # リスクレベルを判定
        high_priority_count = sum(1 for s in plan["steps"] if s["priority"] == "high")
        if high_priority_count >= 3:
            plan["risk_level"] = "high"
        elif high_priority_count >= 1:
            plan["risk_level"] = "medium"
        
        return plan
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """タスクを実行"""
        if task == "improve":
            bottlenecks = params.get("bottlenecks", [])
            current_config = params.get("current_config")
            result = self.generate_improvements(bottlenecks, current_config)
            return {
                "status": "ok",
                "result": result,
            }
        elif task == "plan":
            improvements = params.get("improvements", [])
            auto_apply = params.get("auto_apply", False)
            result = self.create_improvement_plan(improvements, auto_apply)
            return {
                "status": "ok",
                "result": result,
            }
        else:
            return super().execute_task(task, params)


# FastAPIエンドポイント

@app.post("/api/improve", response_model=ImprovementPlan)
async def generate_improvements(request: ImprovementRequest):
    """改善提案を生成"""
    mini = ImprovementMini()
    result = mini.generate_improvements(
        bottlenecks=request.bottlenecks,
        current_config=request.current_config,
    )
    return result


@app.post("/api/plan")
async def create_plan(request: ImprovementRequest):
    """改善計画を作成"""
    mini = ImprovementMini()
    improvements_result = mini.generate_improvements(
        bottlenecks=request.bottlenecks,
        current_config=request.current_config,
    )
    plan = mini.create_improvement_plan(
        improvements=improvements_result["improvements"],
        auto_apply=request.auto_apply,
    )
    return {
        "improvements": improvements_result,
        "plan": plan,
    }


@app.get("/api/status")
async def get_status():
    """ステータスを取得"""
    return {
        "status": "ok",
        "mini_id": "improvement_001",
        "capabilities": ["improve", "plan"],
    }












