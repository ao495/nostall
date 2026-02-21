"""
verification_runner.py
VerificationRunner - NoStall OS専用の自動テスト走行体

TesterMiniと連携し、統計を収集する
"""
from __future__ import annotations

import logging
from typing import Dict, Any, List, Optional
from pathlib import Path
from datetime import datetime

from .tester_mini import TesterMini
from .loop_logger import LoopLogger
from .experience_scorer import ExperienceScorer
from .pattern_registry import PatternRegistry

logger = logging.getLogger("verification_runner")


class VerificationRunner:
    """
    NoStall OS専用の自動テスト走行体
    
    TesterMiniと連携し、統計を収集する
    """
    
    def __init__(
        self,
        commander_url: str = "http://127.0.0.1:8200",
        loop_logger: Optional[LoopLogger] = None,
    ):
        """
        Parameters
        ----------
        commander_url : str
            CommanderのURL
        loop_logger : Optional[LoopLogger]
            LoopLoggerインスタンス
        """
        self.commander_url = commander_url
        self.tester = TesterMini(commander_url=commander_url)
        self.loop_logger = loop_logger or LoopLogger()
        self.experience_scorer = ExperienceScorer()
        self.pattern_registry = PatternRegistry()
    
    def collect_statistics(self) -> Dict[str, Any]:
        """
        統計を収集
        
        Returns
        -------
        Dict[str, Any]
            統計データ
        """
        logger.info("[VerificationRunner] Collecting statistics...")
        
        # ループ統計
        loop_stats = self.loop_logger.get_loop_stats()
        
        # ZeroToken統計
        loops = self.loop_logger.get_recent_loops(limit=100)
        zero_token_data = []
        for loop in loops:
            metadata = loop.get("metadata", {})
            zero_token_stats = metadata.get("zero_token_stats")
            if zero_token_stats:
                zero_token_data.append(zero_token_stats)
        
        zero_token_summary = {}
        if zero_token_data:
            total_original = sum(d.get("original_tokens", 0) for d in zero_token_data)
            total_compressed = sum(d.get("compressed_tokens", 0) for d in zero_token_data)
            total_saved = sum(d.get("saved_tokens", 0) for d in zero_token_data)
            avg_saving = sum(d.get("saving_ratio", 0.0) for d in zero_token_data) / len(zero_token_data)
            
            zero_token_summary = {
                "avg_saving_ratio": avg_saving,
                "total_original_tokens": total_original,
                "total_compressed_tokens": total_compressed,
                "total_saved_tokens": total_saved,
                "sample_count": len(zero_token_data),
            }
        
        # Self-Correct統計
        self_correct_stats = self._collect_self_correct_stats(loops)
        
        # ReAct Planner統計
        react_planner_stats = self._collect_react_planner_stats(loops)
        
        # Pattern統計
        pattern_stats = self._collect_pattern_stats()
        
        # Miniランキング
        mini_ranking = self.experience_scorer.get_mini_ranking(loops=loops)
        
        # GFlowNet統計
        gflownet_stats = self._collect_gflownet_stats(loops)
        
        return {
            "timestamp": datetime.now().isoformat(),
            "loop_stats": loop_stats,
            "zero_token_stats": zero_token_summary,
            "self_correct_stats": self_correct_stats,
            "react_planner_stats": react_planner_stats,
            "pattern_stats": pattern_stats,
            "mini_ranking": mini_ranking[:10],  # Top 10
            "gflownet_stats": gflownet_stats,
        }
    
    def _collect_self_correct_stats(self, loops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Self-Correct統計を収集"""
        total_retries = 0
        total_self_checks = 0
        successful_recoveries = 0
        
        for loop in loops:
            steps = loop.get("steps", [])
            for step in steps:
                self_check = step.get("self_check")
                if self_check:
                    total_self_checks += 1
                    if self_check.get("ok", False):
                        successful_recoveries += 1
                
                # リトライ回数をカウント（同じMiniが連続で呼ばれた場合）
                # これは簡易的な方法。実際のリトライ回数はmetadataから取得すべき
        
        recovery_rate = successful_recoveries / total_self_checks if total_self_checks > 0 else 0.0
        
        return {
            "total_self_checks": total_self_checks,
            "successful_recoveries": successful_recoveries,
            "recovery_rate": recovery_rate,
        }
    
    def _collect_react_planner_stats(self, loops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """ReAct Planner統計を収集"""
        total_plans = 0
        total_plan_steps = 0
        plans_with_dependencies = 0
        
        for loop in loops:
            metadata = loop.get("metadata", {})
            plan = metadata.get("plan")
            if plan:
                total_plans += 1
                if isinstance(plan, dict):
                    steps = plan.get("steps", [])
                    total_plan_steps += len(steps)
                    if plan.get("has_dependencies", False):
                        plans_with_dependencies += 1
        
        avg_plan_steps = total_plan_steps / total_plans if total_plans > 0 else 0.0
        
        return {
            "total_plans": total_plans,
            "avg_plan_steps": avg_plan_steps,
            "plans_with_dependencies": plans_with_dependencies,
        }
    
    def _collect_pattern_stats(self) -> Dict[str, Any]:
        """Pattern統計を収集"""
        # PatternRegistryのpatternsは辞書なので、values()で全パターンを取得
        all_patterns = list(self.pattern_registry.patterns.values())
        good_patterns = self.pattern_registry.get_good_patterns()
        
        return {
            "total_patterns": len(all_patterns),
            "good_patterns": len(good_patterns),
            "pattern_growth": len(all_patterns),  # 簡易版
        }
    
    def _collect_gflownet_stats(self, loops: List[Dict[str, Any]]) -> Dict[str, Any]:
        """GFlowNet統計を収集"""
        total_explorations = 0
        total_branches = 0
        successful_explorations = 0
        avg_branch_score = 0.0
        exploration_policies = {}
        
        for loop in loops:
            metadata = loop.get("metadata", {})
            plan = metadata.get("plan")
            if plan and isinstance(plan, dict):
                exploration_stats = plan.get("exploration_stats")
                if exploration_stats:
                    total_explorations += 1
                    total_branches += exploration_stats.get("total_branches", 0)
                    best_score = exploration_stats.get("best_score", 0.0)
                    avg_branch_score += best_score
                    
                    if best_score > 0.7:  # 高スコアの探索を成功と見なす
                        successful_explorations += 1
                    
                    # 探索政策を記録（policyが含まれている場合）
                    policy = exploration_stats.get("policy", "unknown")
                    exploration_policies[policy] = exploration_policies.get(policy, 0) + 1
        
        avg_branch_score = avg_branch_score / total_explorations if total_explorations > 0 else 0.0
        exploration_success_rate = successful_explorations / total_explorations if total_explorations > 0 else 0.0
        
        return {
            "total_explorations": total_explorations,
            "total_branches": total_branches,
            "avg_branches_per_exploration": total_branches / total_explorations if total_explorations > 0 else 0.0,
            "exploration_success_rate": exploration_success_rate,
            "avg_branch_score": avg_branch_score,
            "exploration_policies": exploration_policies,
        }
    
    def run_verification(
        self,
        test_cases: Optional[List[Dict[str, Any]]] = None,
        collect_stats: bool = True,
    ) -> Dict[str, Any]:
        """
        検証を実行
        
        Parameters
        ----------
        test_cases : Optional[List[Dict[str, Any]]]
            テストケースのリスト
        collect_stats : bool
            統計を収集するかどうか
        
        Returns
        -------
        Dict[str, Any]
            検証結果
        """
        logger.info("[VerificationRunner] Starting verification...")
        
        # テスト実行前の統計
        stats_before = self.collect_statistics() if collect_stats else {}
        
        # テスト実行
        test_results = self.tester.run_all_tests(test_cases=test_cases)
        test_summary = self.tester.get_summary()
        
        # テスト実行後の統計
        stats_after = self.collect_statistics() if collect_stats else {}
        
        # 差分を計算
        diff = self._calculate_diff(stats_before, stats_after) if collect_stats else {}
        
        return {
            "test_results": test_results,
            "test_summary": test_summary,
            "stats_before": stats_before,
            "stats_after": stats_after,
            "diff": diff,
        }
    
    def _calculate_diff(
        self,
        stats_before: Dict[str, Any],
        stats_after: Dict[str, Any],
    ) -> Dict[str, Any]:
        """統計の差分を計算"""
        diff = {}
        
        # ループ統計の差分
        loop_stats_before = stats_before.get("loop_stats", {})
        loop_stats_after = stats_after.get("loop_stats", {})
        
        if loop_stats_before and loop_stats_after:
            success_rate_before = loop_stats_before.get("success_rate", 0.0)
            success_rate_after = loop_stats_after.get("success_rate", 0.0)
            diff["success_rate_change"] = success_rate_after - success_rate_before
        
        # Pattern統計の差分
        pattern_stats_before = stats_before.get("pattern_stats", {})
        pattern_stats_after = stats_after.get("pattern_stats", {})
        
        if pattern_stats_before and pattern_stats_after:
            pattern_growth_before = pattern_stats_before.get("pattern_growth", 0)
            pattern_growth_after = pattern_stats_after.get("pattern_growth", 0)
            diff["pattern_growth"] = pattern_growth_after - pattern_growth_before
        
        return diff

