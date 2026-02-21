"""
strategy_map.py
Strategy Map - 戦略マップ可視化

Pattern Map を戦略マップ化する
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict
import logging

logger = logging.getLogger("strategy_map")


class StrategyMap:
    """
    戦略マップ生成クラス
    
    タスクごとの最適ルート、ルートの派生、Mini ごとの貢献度を可視化
    """
    
    def __init__(self):
        """初期化"""
        pass
    
    def build_strategy_graph(
        self,
        loops: List[Dict[str, Any]],
        task_type: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        戦略グラフを構築
        
        Parameters
        ----------
        loops : List[Dict[str, Any]]
            ループ実行結果のリスト
        task_type : Optional[str]
            タスクタイプ（フィルタ用）
        
        Returns
        -------
        Dict[str, Any]
            戦略グラフデータ
        """
        # タスクタイプでフィルタ
        if task_type:
            loops = [loop for loop in loops if loop.get("task_type") == task_type]
        
        # ノード（Mini）とエッジ（遷移）を構築
        nodes = {}  # mini_name -> {count, pattern_applied_count, avg_confidence}
        edges = defaultdict(int)  # (from_mini, to_mini) -> count
        
        # 最適ルートを特定（成功率が高く、ステップ数が少ない）
        optimal_routes = []
        
        for loop in loops:
            steps = loop.get("steps", [])
            if not steps:
                continue
            
            # ルートを構築
            route = []
            for i, step in enumerate(steps):
                mini = step.get("mini", "unknown")
                pattern_applied = step.get("pattern_applied", False)
                confidence = step.get("confidence", 0.0)
                
                # ノード情報を更新
                if mini not in nodes:
                    nodes[mini] = {
                        "count": 0,
                        "pattern_applied_count": 0,
                        "total_confidence": 0.0,
                    }
                
                nodes[mini]["count"] += 1
                if pattern_applied:
                    nodes[mini]["pattern_applied_count"] += 1
                nodes[mini]["total_confidence"] += confidence
                
                route.append(mini)
                
                # エッジ情報を更新
                if i > 0:
                    prev_mini = steps[i-1].get("mini", "unknown")
                    edges[(prev_mini, mini)] += 1
            
            # ルートの成功情報を記録
            is_success = loop.get("status", loop.get("final_status")) == "done"
            optimal_routes.append({
                "route": route,
                "step_count": len(steps),
                "success": is_success,
                "duration_ms": loop.get("duration_ms", 0),
            })
        
        # ノードの統計を計算
        node_data = []
        for mini, stats in nodes.items():
            avg_confidence = stats["total_confidence"] / stats["count"] if stats["count"] > 0 else 0.0
            pattern_usage_rate = (stats["pattern_applied_count"] / stats["count"]) * 100 if stats["count"] > 0 else 0.0
            
            node_data.append({
                "id": mini,
                "label": mini,
                "count": stats["count"],
                "pattern_usage_rate": pattern_usage_rate,
                "avg_confidence": avg_confidence,
                "contribution_score": stats["count"] * pattern_usage_rate * avg_confidence / 100,
            })
        
        # エッジデータを構築
        edge_data = []
        for (from_mini, to_mini), count in edges.items():
            edge_data.append({
                "from": from_mini,
                "to": to_mini,
                "weight": count,
                "label": str(count),
            })
        
        # 最適ルートを特定（成功率が高く、ステップ数が少ない）
        success_routes = [r for r in optimal_routes if r["success"]]
        if success_routes:
            # ステップ数でソート（少ない順）
            success_routes.sort(key=lambda x: x["step_count"])
            optimal_route = success_routes[0]["route"] if success_routes else []
        else:
            optimal_route = []
        
        # ルートの派生を検出
        route_variations = self._detect_route_variations(optimal_routes)
        
        return {
            "nodes": node_data,
            "edges": edge_data,
            "optimal_route": optimal_route,
            "route_variations": route_variations,
            "total_loops": len(loops),
        }
    
    def _detect_route_variations(self, routes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        ルートの派生を検出
        
        Parameters
        ----------
        routes : List[Dict[str, Any]]
            ルートのリスト
        
        Returns
        -------
        List[Dict[str, Any]]
            ルートの派生情報
        """
        # ルートを正規化（共通部分と分岐部分を特定）
        if not routes:
            return []
        
        # 最も短いルートをベースとする
        base_route = min(routes, key=lambda x: x["step_count"])["route"]
        
        variations = []
        for route in routes:
            if route["route"] == base_route:
                continue
            
            # 共通部分と分岐部分を特定
            common_prefix = []
            for i, step in enumerate(route["route"]):
                if i < len(base_route) and step == base_route[i]:
                    common_prefix.append(step)
                else:
                    break
            
            if len(common_prefix) < len(base_route):
                variations.append({
                    "base_route": base_route,
                    "variation_route": route["route"],
                    "common_prefix": common_prefix,
                    "branch_point": len(common_prefix),
                    "success": route["success"],
                    "step_count": route["step_count"],
                })
        
        return variations
    
    def get_mini_contribution(self, loops: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Mini ごとの貢献度を計算
        
        Parameters
        ----------
        loops : List[Dict[str, Any]]
            ループ実行結果のリスト
        
        Returns
        -------
        List[Dict[str, Any]]
            Mini ごとの貢献度情報
        """
        mini_stats = defaultdict(lambda: {
            "total_steps": 0,
            "pattern_applied_steps": 0,
            "total_confidence": 0.0,
            "success_loops": 0,
            "total_loops": 0,
        })
        
        for loop in loops:
            steps = loop.get("steps", [])
            is_success = loop.get("status", loop.get("final_status")) == "done"
            
            for step in steps:
                mini = step.get("mini", "unknown")
                stats = mini_stats[mini]
                
                stats["total_steps"] += 1
                if step.get("pattern_applied", False):
                    stats["pattern_applied_steps"] += 1
                stats["total_confidence"] += step.get("confidence", 0.0)
            
            if is_success:
                for step in steps:
                    mini = step.get("mini", "unknown")
                    mini_stats[mini]["success_loops"] += 1
            
            for step in steps:
                mini = step.get("mini", "unknown")
                mini_stats[mini]["total_loops"] += 1
        
        # 貢献度を計算
        contributions = []
        for mini, stats in mini_stats.items():
            pattern_usage_rate = (stats["pattern_applied_steps"] / stats["total_steps"]) * 100 if stats["total_steps"] > 0 else 0.0
            avg_confidence = stats["total_confidence"] / stats["total_steps"] if stats["total_steps"] > 0 else 0.0
            success_contribution = (stats["success_loops"] / stats["total_loops"]) * 100 if stats["total_loops"] > 0 else 0.0
            
            # 貢献度スコア = パターン使用率 × 平均信頼度 × 成功貢献度
            contribution_score = pattern_usage_rate * avg_confidence * success_contribution / 10000
            
            contributions.append({
                "mini": mini,
                "contribution_score": contribution_score,
                "pattern_usage_rate": pattern_usage_rate,
                "avg_confidence": avg_confidence,
                "success_contribution": success_contribution,
                "total_steps": stats["total_steps"],
            })
        
        # 貢献度でソート
        contributions.sort(key=lambda x: x["contribution_score"], reverse=True)
        return contributions




