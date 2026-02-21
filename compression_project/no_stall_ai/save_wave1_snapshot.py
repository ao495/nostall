"""
save_wave1_snapshot.py
第1波スナップショット保存 - 進化前の状態を記録

第1波の各種統計をスナップショットとして保存し、
第2波以降との比較に使用
"""
from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.loop_logger import LoopLogger
from no_stall.experience_scorer import ExperienceScorer
from no_stall.pattern_registry import PatternRegistry
from no_stall.pattern_evolution_logger import PatternEvolutionLogger


class Wave1Snapshot:
    """
    第1波スナップショット保存
    
    第1波の各種統計を記録し、将来の比較に使用
    """
    
    def __init__(self):
        self.snapshot_dir = BASE / "logs" / "v1_wave1_snapshot"
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
    
    def save_snapshot(self) -> Path:
        """
        スナップショットを保存
        
        Returns
        -------
        Path
            保存されたスナップショットファイルのパス
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        print("=" * 60)
        print("第1波スナップショット保存")
        print("=" * 60)
        
        snapshot_data = {
            "timestamp": datetime.now().isoformat(),
            "version": "v1_wave1",
            "description": "第1波（Self-Correct / MiniScorer / ReActPlanner）完成時点のスナップショット",
        }
        
        # 1. Loop Logs 統計
        print("\n[1/5] Loop Logs 統計を収集...")
        try:
            logger = LoopLogger()
            loop_stats = logger.get_loop_stats()
            snapshot_data["loop_stats"] = loop_stats
            
            # 最近のループを取得
            recent_loops = logger.get_recent_loops(limit=100)
            snapshot_data["recent_loops_count"] = len(recent_loops)
            snapshot_data["recent_loops_sample"] = recent_loops[:10] if recent_loops else []
            
            print(f"  ループ総数: {loop_stats.get('total_loops', 0)}")
            print(f"  成功率: {loop_stats.get('success_rate', 0.0) * 100:.1f}%")
        except Exception as e:
            print(f"  エラー: {e}")
            snapshot_data["loop_stats"] = {"error": str(e)}
        
        # 2. Self-Correct 統計
        print("\n[2/5] Self-Correct 統計を収集...")
        try:
            logger = LoopLogger()
            loops = logger.get_recent_loops(limit=1000)
            
            self_check_stats = {
                "total_steps": 0,
                "self_check_ok": 0,
                "self_check_retries": 0,
                "recovery_success": 0,
            }
            
            for loop in loops:
                steps = loop.get("steps", [])
                for step in steps:
                    self_check = step.get("self_check", {})
                    if self_check:
                        self_check_stats["total_steps"] += 1
                        if self_check.get("ok", True):
                            self_check_stats["self_check_ok"] += 1
                        retries = self_check.get("retries", 0)
                        self_check_stats["self_check_retries"] += retries
                        if not self_check.get("ok", True) and loop.get("status", loop.get("final_status")) == "done":
                            self_check_stats["recovery_success"] += 1
            
            if self_check_stats["total_steps"] > 0:
                self_check_stats["recovery_rate"] = (self_check_stats["recovery_success"] / self_check_stats["total_steps"]) * 100
                self_check_stats["avg_retries"] = self_check_stats["self_check_retries"] / self_check_stats["total_steps"]
            else:
                self_check_stats["recovery_rate"] = 0.0
                self_check_stats["avg_retries"] = 0.0
            
            snapshot_data["self_correct_stats"] = self_check_stats
            print(f"  Self-Check実行回数: {self_check_stats['total_steps']}")
            print(f"  自動リカバリ成功率: {self_check_stats['recovery_rate']:.1f}%")
            print(f"  平均リトライ回数: {self_check_stats['avg_retries']:.2f}")
        except Exception as e:
            print(f"  エラー: {e}")
            snapshot_data["self_correct_stats"] = {"error": str(e)}
        
        # 3. MiniScorer 統計
        print("\n[3/5] MiniScorer 統計を収集...")
        try:
            scorer = ExperienceScorer()
            logger = LoopLogger()
            loops = logger.get_recent_loops(limit=1000)
            
            ranking = scorer.get_mini_ranking(loops)
            snapshot_data["mini_ranking"] = ranking[:20]  # 上位20位まで
            
            # Mini ごとの統計
            mini_stats = {}
            for mini_data in ranking:
                mini_name = mini_data["mini"]
                mini_stats[mini_name] = {
                    "score": mini_data["score"],
                    "pattern_usage_rate": mini_data["pattern_usage_rate"],
                }
            
            snapshot_data["mini_stats"] = mini_stats
            print(f"  Mini 総数: {len(ranking)}")
            if ranking:
                print(f"  トップMini: {ranking[0]['mini']} (スコア: {ranking[0]['score']:.1f})")
        except Exception as e:
            print(f"  エラー: {e}")
            snapshot_data["mini_ranking"] = []
            snapshot_data["mini_stats"] = {}
        
        # 4. ReAct Planner 統計
        print("\n[4/5] ReAct Planner 統計を収集...")
        try:
            logger = LoopLogger()
            loops = logger.get_recent_loops(limit=1000)
            
            plan_stats = {
                "total_plans": 0,
                "total_plan_steps": 0,
                "successful_plans": 0,
                "avg_plan_steps": 0.0,
                "plan_success_rate": 0.0,
            }
            
            for loop in loops:
                plan = loop.get("plan", {})
                if plan:
                    plan_stats["total_plans"] += 1
                    plan_steps = plan.get("steps", [])
                    plan_stats["total_plan_steps"] += len(plan_steps)
                    
                    if loop.get("status", loop.get("final_status")) == "done":
                        plan_stats["successful_plans"] += 1
            
            if plan_stats["total_plans"] > 0:
                plan_stats["avg_plan_steps"] = plan_stats["total_plan_steps"] / plan_stats["total_plans"]
                plan_stats["plan_success_rate"] = (plan_stats["successful_plans"] / plan_stats["total_plans"]) * 100
            
            snapshot_data["react_planner_stats"] = plan_stats
            print(f"  計画生成数: {plan_stats['total_plans']}")
            print(f"  平均計画ステップ数: {plan_stats['avg_plan_steps']:.1f}")
            print(f"  計画成功率: {plan_stats['plan_success_rate']:.1f}%")
        except Exception as e:
            print(f"  エラー: {e}")
            snapshot_data["react_planner_stats"] = {"error": str(e)}
        
        # 5. Pattern Registry 統計
        print("\n[5/5] Pattern Registry 統計を収集...")
        try:
            registry = PatternRegistry()
            good_patterns = registry.get_good_patterns()
            
            pattern_stats = {
                "total_good_patterns": len(good_patterns),
                "patterns": [],
            }
            
            for pattern in good_patterns[:50]:  # 上位50パターンまで
                pattern_stats["patterns"].append({
                    "hash": pattern.get("hash", "unknown"),
                    "success_rate": pattern.get("success_rate", 0.0),
                    "avg_duration_ms": pattern.get("avg_duration_ms", 0.0),
                    "execution_count": pattern.get("execution_count", 0),
                })
            
            snapshot_data["pattern_stats"] = pattern_stats
            print(f"  Good Pattern 総数: {pattern_stats['total_good_patterns']}")
        except Exception as e:
            print(f"  エラー: {e}")
            snapshot_data["pattern_stats"] = {"error": str(e)}
        
        # スナップショットを保存
        snapshot_file = self.snapshot_dir / f"snapshot_{timestamp}.json"
        with open(snapshot_file, "w", encoding="utf-8") as f:
            json.dump(snapshot_data, f, ensure_ascii=False, indent=2)
        
        print(f"\n{'=' * 60}")
        print(f"スナップショットを保存しました: {snapshot_file}")
        print(f"{'=' * 60}")
        
        return snapshot_file


if __name__ == "__main__":
    snapshot = Wave1Snapshot()
    snapshot_file = snapshot.save_snapshot()
    print(f"\n保存先: {snapshot_file}")




