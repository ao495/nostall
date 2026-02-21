"""
loop_viewer.py
Loop Viewer - ループログの可視化ツール

AIループの実行履歴を可視化する簡易ツール
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import sys

from .loop_logger import LoopLogger


def view_recent_loops(limit: int = 10):
    """
    最近のループを表示
    
    Parameters
    ----------
    limit : int
        表示件数
    """
    logger = LoopLogger()
    loops = logger.get_recent_loops(limit=limit)
    
    if not loops:
        print("No loops found.")
        return
    
    print("=" * 80)
    print(f"Recent Loops (showing {len(loops)} loops)")
    print("=" * 80)
    
    for i, loop in enumerate(loops, 1):
        print(f"\n--- Loop {i}: {loop.get('loop_id', 'unknown')} ---")
        print(f"Task: {loop.get('task_type', 'unknown')} | Target: {loop.get('target', 'N/A')}")
        print(f"Status: {loop.get('status', loop.get('final_status', 'unknown'))}")
        print(f"Steps: {loop.get('step_count', loop.get('iterations', 0))} | Retries: {loop.get('retries', 0)}")
        print(f"Duration: {loop.get('duration_ms', 0):.2f}ms")
        print(f"Started: {loop.get('started_at', loop.get('created_at', 'unknown'))}")
        
        print("\nSteps:")
        for step in loop.get('steps', []):
            mini = step.get('mini', 'unknown')
            result = step.get('result', 'unknown')
            next_op = step.get('next', 'unknown')
            confidence = step.get('confidence', 0.0)
            duration = step.get('duration_ms', 0.0)
            duration_str = f"{duration:.1f}ms" if duration > 0 else "N/A"
            print(f"  [{step.get('index', '?')}] {mini:12} → {result:8} → {next_op:10} (conf: {confidence:.2f}, {duration_str})")


def view_loop_stats():
    """
    ループ統計を表示
    """
    logger = LoopLogger()
    stats = logger.get_loop_stats()
    
    print("=" * 80)
    print("Loop Statistics")
    print("=" * 80)
    print(f"Total Loops: {stats.get('total_loops', 0)}")
    print(f"Successful: {stats.get('successful_loops', 0)}")
    print(f"Success Rate: {stats.get('success_rate', 0.0):.2%}")
    print(f"Avg Duration: {stats.get('avg_duration_ms', 0.0):.2f}ms")
    print(f"Avg Iterations: {stats.get('avg_iterations', 0.0):.2f}")
    print(f"Log File: {stats.get('log_file', 'N/A')}")


def view_loop_detail(loop_id: str):
    """
    特定のループの詳細を表示
    
    Parameters
    ----------
    loop_id : str
        ループID
    """
    logger = LoopLogger()
    loops = logger.get_recent_loops(limit=1000)  # 十分な件数を取得
    
    target_loop = None
    for loop in loops:
        if loop.get('loop_id') == loop_id:
            target_loop = loop
            break
    
    if not target_loop:
        print(f"Loop {loop_id} not found.")
        return
    
    print("=" * 80)
    print(f"Loop Detail: {loop_id}")
    print("=" * 80)
    print(json.dumps(target_loop, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "stats":
            view_loop_stats()
        elif command == "detail" and len(sys.argv) > 2:
            view_loop_detail(sys.argv[2])
        else:
            limit = int(sys.argv[1]) if sys.argv[1].isdigit() else 10
            view_recent_loops(limit=limit)
    else:
        view_recent_loops(limit=10)

