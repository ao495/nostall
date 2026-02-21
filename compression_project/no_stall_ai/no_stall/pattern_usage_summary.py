"""
pattern_usage_summary.py
Pattern Usage Summary - パターン使用状況の集計

各タスクで何回パターンが適用されたかを横断集計
"""
import json
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime, timezone
from collections import defaultdict

class PatternUsageSummary:
    """
    パターン使用状況の集計クラス
    """
    
    def __init__(self, log_dir: str = "loop_logs", summary_file: str = "pattern_usage_summary.jsonl"):
        """
        Parameters
        ----------
        log_dir : str
            ログディレクトリ
        summary_file : str
            サマリーファイル名
        """
        self.log_dir = Path(log_dir)
        self.summary_file = self.log_dir / summary_file
        self.log_dir.mkdir(parents=True, exist_ok=True)
    
    def analyze_loop_logs(self, limit: int = 1000) -> List[Dict[str, Any]]:
        """
        ループログを分析してパターン使用状況を集計
        
        Parameters
        ----------
        limit : int
            分析するループ数の上限
        
        Returns
        -------
        List[Dict[str, Any]]
            パターン使用状況のサマリー
        """
        from .loop_logger import LoopLogger
        
        logger = LoopLogger(log_dir=str(self.log_dir))
        loops = logger.get_recent_loops(limit=limit)
        
        summaries = []
        
        for loop in loops:
            task_type = loop.get("task_type", "unknown")
            target = loop.get("target", "unknown")
            steps = loop.get("steps", [])
            
            # パターン使用状況を集計
            pattern_applied_count = 0
            pattern_hashes = set()
            pattern_success_rates = []
            
            for step in steps:
                if step.get("pattern_applied", False):
                    pattern_applied_count += 1
                    pattern_hash = step.get("pattern_hash")
                    if pattern_hash:
                        pattern_hashes.add(pattern_hash)
                    pattern_success_rate = step.get("pattern_success_rate", 0.0)
                    if pattern_success_rate > 0:
                        pattern_success_rates.append(pattern_success_rate)
            
            pattern_usage_rate = (pattern_applied_count / len(steps)) * 100 if steps else 0
            avg_pattern_success_rate = sum(pattern_success_rates) / len(pattern_success_rates) if pattern_success_rates else 0.0
            
            summary = {
                "loop_id": loop.get("loop_id", "unknown"),
                "task_type": task_type,
                "target": target,
                "started_at": loop.get("started_at", ""),
                "finished_at": loop.get("finished_at", ""),
                "status": loop.get("status", loop.get("final_status", "unknown")),
                "step_count": len(steps),
                "pattern_applied_count": pattern_applied_count,
                "pattern_usage_rate": pattern_usage_rate,
                "pattern_hashes": list(pattern_hashes),
                "unique_pattern_count": len(pattern_hashes),
                "avg_pattern_success_rate": avg_pattern_success_rate,
                "duration_ms": loop.get("duration_ms", 0),
            }
            
            summaries.append(summary)
        
        return summaries
    
    def save_summary(self, summaries: List[Dict[str, Any]]) -> None:
        """
        サマリーを保存
        
        Parameters
        ----------
        summaries : List[Dict[str, Any]]
            サマリーのリスト
        """
        with open(self.summary_file, "w", encoding="utf-8") as f:
            for summary in summaries:
                f.write(json.dumps(summary, ensure_ascii=False) + "\n")
    
    def get_task_type_stats(self, summaries: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """
        タスクタイプ別の統計を取得
        
        Parameters
        ----------
        summaries : List[Dict[str, Any]]
            サマリーのリスト
        
        Returns
        -------
        Dict[str, Dict[str, Any]]
            タスクタイプ別の統計
        """
        task_stats = defaultdict(lambda: {
            "total_runs": 0,
            "total_pattern_applied": 0,
            "total_steps": 0,
            "total_duration_ms": 0,
            "success_count": 0,
            "pattern_usage_rates": [],
            "pattern_success_rates": [],
        })
        
        for summary in summaries:
            task_type = summary.get("task_type", "unknown")
            stats = task_stats[task_type]
            
            stats["total_runs"] += 1
            stats["total_pattern_applied"] += summary.get("pattern_applied_count", 0)
            stats["total_steps"] += summary.get("step_count", 0)
            stats["total_duration_ms"] += summary.get("duration_ms", 0)
            
            if summary.get("status") == "done":
                stats["success_count"] += 1
            
            pattern_usage_rate = summary.get("pattern_usage_rate", 0.0)
            if pattern_usage_rate > 0:
                stats["pattern_usage_rates"].append(pattern_usage_rate)
            
            pattern_success_rate = summary.get("avg_pattern_success_rate", 0.0)
            if pattern_success_rate > 0:
                stats["pattern_success_rates"].append(pattern_success_rate)
        
        # 統計を計算
        result = {}
        for task_type, stats in task_stats.items():
            result[task_type] = {
                "total_runs": stats["total_runs"],
                "success_rate": stats["success_count"] / stats["total_runs"] if stats["total_runs"] > 0 else 0.0,
                "avg_steps": stats["total_steps"] / stats["total_runs"] if stats["total_runs"] > 0 else 0.0,
                "avg_duration_ms": stats["total_duration_ms"] / stats["total_runs"] if stats["total_runs"] > 0 else 0.0,
                "avg_pattern_usage_rate": sum(stats["pattern_usage_rates"]) / len(stats["pattern_usage_rates"]) if stats["pattern_usage_rates"] else 0.0,
                "avg_pattern_success_rate": sum(stats["pattern_success_rates"]) / len(stats["pattern_success_rates"]) if stats["pattern_success_rates"] else 0.0,
                "pattern_applied_per_step": stats["total_pattern_applied"] / stats["total_steps"] if stats["total_steps"] > 0 else 0.0,
            }
        
        return result

def main():
    """
    メイン関数
    """
    print("=" * 80)
    print("Pattern Usage Summary Generator")
    print("=" * 80)
    
    summary_gen = PatternUsageSummary()
    
    print("\n[1] ループログを分析中...")
    summaries = summary_gen.analyze_loop_logs(limit=1000)
    print(f"  分析したループ数: {len(summaries)}")
    
    print("\n[2] サマリーを保存中...")
    summary_gen.save_summary(summaries)
    print(f"  保存先: {summary_gen.summary_file}")
    
    print("\n[3] タスクタイプ別統計を計算中...")
    task_stats = summary_gen.get_task_type_stats(summaries)
    
    print("\nタスクタイプ別統計:")
    for task_type, stats in task_stats.items():
        print(f"\n  {task_type}:")
        print(f"    実行回数: {stats['total_runs']}")
        print(f"    成功率: {stats['success_rate']:.1%}")
        print(f"    平均ステップ数: {stats['avg_steps']:.1f}")
        print(f"    平均実行時間: {stats['avg_duration_ms']:.1f}ms")
        print(f"    平均パターン使用率: {stats['avg_pattern_usage_rate']:.1f}%")
        print(f"    平均パターン成功率: {stats['avg_pattern_success_rate']:.1%}")
        print(f"    ステップあたりのパターン適用数: {stats['pattern_applied_per_step']:.2f}")
    
    print("\n" + "=" * 80)
    print("完了")
    print("=" * 80)

if __name__ == "__main__":
    main()




