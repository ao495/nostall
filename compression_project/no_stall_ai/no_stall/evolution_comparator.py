"""
evolution_comparator.py
OS Evolution Comparator - 進化比較エンジン

第1波スナップショットと現行バージョンを比較し、進化を可視化
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
from collections import defaultdict
import logging

logger = logging.getLogger("evolution_comparator")


class EvolutionComparator:
    """
    OS 進化比較エンジン
    
    スナップショットと現行データを比較して進化を分析
    """
    
    def __init__(self, snapshot_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        snapshot_dir : Optional[Path]
            スナップショットディレクトリ
        """
        if snapshot_dir is None:
            base = Path(__file__).resolve().parent.parent
            snapshot_dir = base / "logs" / "v1_wave1_snapshot"
        
        self.snapshot_dir = Path(snapshot_dir)
    
    def load_snapshots(self) -> Dict[str, Any]:
        """
        スナップショットを読み込む
        
        Returns
        -------
        Dict[str, Any]
            スナップショットデータ
            {
                "baseline": {...},  # 第1波スナップショット
                "profile_comparisons": [...],  # プロファイル比較結果
            }
        """
        snapshots = {
            "baseline": None,
            "profile_comparisons": [],
        }
        
        if not self.snapshot_dir.exists():
            logger.warning(f"Snapshot directory not found: {self.snapshot_dir}")
            return snapshots
        
        # スナップショットファイルを検索
        snapshot_files = sorted(self.snapshot_dir.glob("snapshot_*.json"), reverse=True)
        profile_files = sorted(self.snapshot_dir.glob("profile_comparison_*.json"), reverse=True)
        
        # 最新のベースラインスナップショットを読み込み
        if snapshot_files:
            try:
                with open(snapshot_files[0], "r", encoding="utf-8") as f:
                    snapshots["baseline"] = json.load(f)
                logger.info(f"Loaded baseline snapshot: {snapshot_files[0].name}")
            except Exception as e:
                logger.error(f"Failed to load baseline snapshot: {e}")
        
        # プロファイル比較結果を読み込み
        for profile_file in profile_files[:3]:  # 最新3件まで
            try:
                with open(profile_file, "r", encoding="utf-8") as f:
                    profile_data = json.load(f)
                    snapshots["profile_comparisons"].append(profile_data)
            except Exception as e:
                logger.error(f"Failed to load profile comparison: {e}")
        
        return snapshots
    
    def get_current_stats(self, loops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        現行バージョンの統計を取得
        
        Parameters
        ----------
        loops : List[Dict[str, Any]]
            現在のループログ
        
        Returns
        -------
        Dict[str, Any]
            現行統計
        """
        from .loop_logger import LoopLogger
        from .experience_scorer import ExperienceScorer
        from .pattern_registry import PatternRegistry
        
        current_stats = {
            "timestamp": datetime.now().isoformat(),
            "version": "current",
        }
        
        # Loop Logs 統計
        try:
            logger = LoopLogger()
            loop_stats = logger.get_loop_stats()
            current_stats["loop_stats"] = loop_stats
        except Exception as e:
            logger.error(f"Failed to get loop stats: {e}")
            current_stats["loop_stats"] = {}
        
        # Self-Correct 統計
        try:
            self_check_stats = self._calculate_self_correct_stats(loops)
            current_stats["self_correct_stats"] = self_check_stats
        except Exception as e:
            logger.error(f"Failed to calculate self-correct stats: {e}")
            current_stats["self_correct_stats"] = {}
        
        # Mini ランキング
        try:
            scorer = ExperienceScorer()
            ranking = scorer.get_mini_ranking(loops)
            current_stats["mini_ranking"] = ranking[:20]
            
            mini_stats = {}
            for mini_data in ranking:
                mini_name = mini_data["mini"]
                mini_stats[mini_name] = {
                    "score": mini_data["score"],
                    "pattern_usage_rate": mini_data["pattern_usage_rate"],
                }
            current_stats["mini_stats"] = mini_stats
        except Exception as e:
            logger.error(f"Failed to get mini ranking: {e}")
            current_stats["mini_ranking"] = []
            current_stats["mini_stats"] = {}
        
        # ReAct Planner 統計
        try:
            plan_stats = self._calculate_react_planner_stats(loops)
            current_stats["react_planner_stats"] = plan_stats
        except Exception as e:
            logger.error(f"Failed to calculate react planner stats: {e}")
            current_stats["react_planner_stats"] = {}
        
        # Pattern Registry 統計
        try:
            registry = PatternRegistry()
            good_patterns = registry.get_good_patterns()
            
            pattern_stats = {
                "total_good_patterns": len(good_patterns),
                "patterns": [
                    {
                        "hash": p.get("hash", "unknown"),
                        "success_rate": p.get("success_rate", 0.0),
                        "avg_duration_ms": p.get("avg_duration_ms", 0.0),
                        "execution_count": p.get("execution_count", 0),
                    }
                    for p in good_patterns[:50]
                ],
            }
            current_stats["pattern_stats"] = pattern_stats
        except Exception as e:
            logger.error(f"Failed to get pattern stats: {e}")
            current_stats["pattern_stats"] = {}
        
        return current_stats
    
    def _calculate_self_correct_stats(self, loops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Self-Correct 統計を計算
        
        Parameters
        ----------
        loops : List[Dict[str, Any]]
            ループログ
        
        Returns
        -------
        Dict[str, Any]
            Self-Correct 統計
        """
        stats = {
            "total_steps": 0,
            "self_check_ok": 0,
            "self_check_retries": 0,
            "recovery_success": 0,
            "recovery_rate": 0.0,
            "avg_retries": 0.0,
        }
        
        for loop in loops:
            steps = loop.get("steps", [])
            for step in steps:
                self_check = step.get("self_check", {})
                if self_check:
                    stats["total_steps"] += 1
                    if self_check.get("ok", True):
                        stats["self_check_ok"] += 1
                    retries = self_check.get("retries", 0)
                    stats["self_check_retries"] += retries
                    if not self_check.get("ok", True) and loop.get("status", loop.get("final_status")) == "done":
                        stats["recovery_success"] += 1
        
        if stats["total_steps"] > 0:
            stats["recovery_rate"] = (stats["recovery_success"] / stats["total_steps"]) * 100
            stats["avg_retries"] = stats["self_check_retries"] / stats["total_steps"]
        
        return stats
    
    def _calculate_react_planner_stats(self, loops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        ReAct Planner 統計を計算
        
        Parameters
        ----------
        loops : List[Dict[str, Any]]
            ループログ
        
        Returns
        -------
        Dict[str, Any]
            ReAct Planner 統計
        """
        stats = {
            "total_plans": 0,
            "total_plan_steps": 0,
            "successful_plans": 0,
            "avg_plan_steps": 0.0,
            "plan_success_rate": 0.0,
        }
        
        for loop in loops:
            plan = loop.get("plan", {})
            if plan:
                stats["total_plans"] += 1
                plan_steps = plan.get("steps", [])
                stats["total_plan_steps"] += len(plan_steps)
                
                if loop.get("status", loop.get("final_status")) == "done":
                    stats["successful_plans"] += 1
        
        if stats["total_plans"] > 0:
            stats["avg_plan_steps"] = stats["total_plan_steps"] / stats["total_plans"]
            stats["plan_success_rate"] = (stats["successful_plans"] / stats["total_plans"]) * 100
        
        return stats
    
    def compare(self, baseline: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
        """
        ベースラインと現行を比較
        
        Parameters
        ----------
        baseline : Dict[str, Any]
            ベースライン（第1波スナップショット）
        current : Dict[str, Any]
            現行統計
        
        Returns
        -------
        Dict[str, Any]
            比較結果
        """
        comparison = {
            "success_rate": self._compare_success_rate(baseline, current),
            "self_correct": self._compare_self_correct(baseline, current),
            "mini_ranking": self._compare_mini_ranking(baseline, current),
            "react_planner": self._compare_react_planner(baseline, current),
            "pattern_registry": self._compare_pattern_registry(baseline, current),
        }
        
        return comparison
    
    def _compare_success_rate(self, baseline: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
        """
        成功率を比較
        
        Parameters
        ----------
        baseline : Dict[str, Any]
            ベースライン
        current : Dict[str, Any]
            現行
        
        Returns
        -------
        Dict[str, Any]
            比較結果
        """
        baseline_rate = baseline.get("loop_stats", {}).get("success_rate", 0.0) * 100
        current_rate = current.get("loop_stats", {}).get("success_rate", 0.0) * 100
        
        return {
            "baseline": baseline_rate,
            "current": current_rate,
            "improvement": current_rate - baseline_rate,
            "improvement_percent": ((current_rate - baseline_rate) / baseline_rate * 100) if baseline_rate > 0 else 0.0,
        }
    
    def _compare_self_correct(self, baseline: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
        """
        Self-Correct を比較
        
        Parameters
        ----------
        baseline : Dict[str, Any]
            ベースライン
        current : Dict[str, Any]
            現行
        
        Returns
        -------
        Dict[str, Any]
            比較結果
        """
        baseline_sc = baseline.get("self_correct_stats", {})
        current_sc = current.get("self_correct_stats", {})
        
        return {
            "recovery_rate": {
                "baseline": baseline_sc.get("recovery_rate", 0.0),
                "current": current_sc.get("recovery_rate", 0.0),
                "improvement": current_sc.get("recovery_rate", 0.0) - baseline_sc.get("recovery_rate", 0.0),
            },
            "avg_retries": {
                "baseline": baseline_sc.get("avg_retries", 0.0),
                "current": current_sc.get("avg_retries", 0.0),
                "improvement": baseline_sc.get("avg_retries", 0.0) - current_sc.get("avg_retries", 0.0),  # 減る方が良い
            },
        }
    
    def _compare_mini_ranking(self, baseline: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
        """
        Mini ランキングを比較
        
        Parameters
        ----------
        baseline : Dict[str, Any]
            ベースライン
        current : Dict[str, Any]
            現行
        
        Returns
        -------
        Dict[str, Any]
            比較結果
        """
        baseline_ranking = {r["mini"]: idx for idx, r in enumerate(baseline.get("mini_ranking", []))}
        current_ranking = {r["mini"]: idx for idx, r in enumerate(current.get("mini_ranking", []))}
        
        # 順位変動を計算
        rank_changes = []
        all_minis = set(list(baseline_ranking.keys()) + list(current_ranking.keys()))
        
        for mini in all_minis:
            baseline_rank = baseline_ranking.get(mini, 999)
            current_rank = current_ranking.get(mini, 999)
            change = baseline_rank - current_rank  # 正の値 = 順位が上がった
            
            rank_changes.append({
                "mini": mini,
                "baseline_rank": baseline_rank + 1 if baseline_rank < 999 else None,
                "current_rank": current_rank + 1 if current_rank < 999 else None,
                "change": change,
            })
        
        rank_changes.sort(key=lambda x: x["current_rank"] or 999)
        
        return {
            "rank_changes": rank_changes[:20],  # 上位20位まで
            "top_improvers": [r for r in rank_changes if r["change"] > 0][:5],
            "top_decliners": [r for r in rank_changes if r["change"] < 0][:5],
        }
    
    def _compare_react_planner(self, baseline: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
        """
        ReAct Planner を比較
        
        Parameters
        ----------
        baseline : Dict[str, Any]
            ベースライン
        current : Dict[str, Any]
            現行
        
        Returns
        -------
        Dict[str, Any]
            比較結果
        """
        baseline_rp = baseline.get("react_planner_stats", {})
        current_rp = current.get("react_planner_stats", {})
        
        return {
            "avg_plan_steps": {
                "baseline": baseline_rp.get("avg_plan_steps", 0.0),
                "current": current_rp.get("avg_plan_steps", 0.0),
                "improvement": baseline_rp.get("avg_plan_steps", 0.0) - current_rp.get("avg_plan_steps", 0.0),  # 減る方が良い
            },
            "plan_success_rate": {
                "baseline": baseline_rp.get("plan_success_rate", 0.0),
                "current": current_rp.get("plan_success_rate", 0.0),
                "improvement": current_rp.get("plan_success_rate", 0.0) - baseline_rp.get("plan_success_rate", 0.0),
            },
        }
    
    def _compare_pattern_registry(self, baseline: Dict[str, Any], current: Dict[str, Any]) -> Dict[str, Any]:
        """
        Pattern Registry を比較
        
        Parameters
        ----------
        baseline : Dict[str, Any]
            ベースライン
        current : Dict[str, Any]
            現行
        
        Returns
        -------
        Dict[str, Any]
            比較結果
        """
        baseline_patterns = baseline.get("pattern_stats", {})
        current_patterns = current.get("pattern_stats", {})
        
        baseline_count = baseline_patterns.get("total_good_patterns", 0)
        current_count = current_patterns.get("total_good_patterns", 0)
        
        return {
            "total_good_patterns": {
                "baseline": baseline_count,
                "current": current_count,
                "growth": current_count - baseline_count,
            },
            "avg_success_rate": {
                "baseline": self._calculate_avg_pattern_success_rate(baseline_patterns),
                "current": self._calculate_avg_pattern_success_rate(current_patterns),
            },
        }
    
    def _calculate_avg_pattern_success_rate(self, pattern_stats: Dict[str, Any]) -> float:
        """
        パターンの平均成功率を計算
        
        Parameters
        ----------
        pattern_stats : Dict[str, Any]
            パターン統計
        
        Returns
        -------
        float
            平均成功率
        """
        patterns = pattern_stats.get("patterns", [])
        if not patterns:
            return 0.0
        
        total_rate = sum(p.get("success_rate", 0.0) for p in patterns)
        return total_rate / len(patterns) if patterns else 0.0
    
    def compare_profiles(self, profile_comparisons: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        プロファイル比較結果を分析
        
        Parameters
        ----------
        profile_comparisons : List[Dict[str, Any]]
            プロファイル比較結果のリスト
        
        Returns
        -------
        Dict[str, Any]
            プロファイル比較分析
        """
        if not profile_comparisons:
            return {}
        
        # 最新の比較結果を使用
        latest = profile_comparisons[0]
        comparison = latest.get("comparison", {})
        
        return {
            "self_correct": comparison.get("self_correct", {}),
            "mini_scorer": comparison.get("mini_scorer", {}),
            "react_planner": comparison.get("react_planner", {}),
        }




