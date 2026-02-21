"""
test_pattern_learning.py
Good Pattern 学習の検証スクリプト

学習前後の挙動の変化を観察する
"""
import requests
import json
import time
from typing import List, Dict, Any

COMMANDER_URL = "http://127.0.0.1:8200"

def run_loop(task_type: str, target: str, text: str) -> Dict[str, Any]:
    """
    ループを実行
    
    Parameters
    ----------
    task_type : str
        タスクタイプ
    target : str
        ターゲット
    text : str
        タスクの説明
    
    Returns
    -------
    Dict[str, Any]
        ループ結果
    """
    request = {
        "op": "clarify",
        "intent": task_type,
        "args": {
            "text": text,
            "name": target,
        },
        "mode": "zero_token"
    }
    
    try:
        response = requests.post(
            f"{COMMANDER_URL}/zero_token/loop",
            json=request,
            params={"max_iterations": 10},
            timeout=30
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"Error: {e}")
        return {}

def analyze_results(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    結果を分析
    
    Parameters
    ----------
    results : List[Dict[str, Any]]
        ループ結果のリスト
    
    Returns
    -------
    Dict[str, Any]
        分析結果
    """
    if not results:
        return {}
    
    # ステップ数の統計
    step_counts = [r.get("iterations", 0) for r in results]
    avg_steps = sum(step_counts) / len(step_counts) if step_counts else 0
    
    # 実行時間の統計
    durations = [r.get("duration_ms", 0) for r in results]
    avg_duration = sum(durations) / len(durations) if durations else 0
    
    # 成功率
    success_count = sum(1 for r in results if r.get("final_status") == "done")
    success_rate = success_count / len(results) if results else 0
    
    # パターン使用率
    pattern_used_count = 0
    for result in results:
        history = result.get("history", [])
        for step in history:
            # pattern_applied フラグをチェック（steps から取得）
            if isinstance(step, dict) and step.get("pattern_applied"):
                pattern_used_count += 1
                break
    
    pattern_usage_rate = pattern_used_count / len(results) if results else 0
    
    return {
        "total_runs": len(results),
        "avg_steps": avg_steps,
        "avg_duration_ms": avg_duration,
        "success_rate": success_rate,
        "pattern_usage_rate": pattern_usage_rate,
    }

def main():
    print("=" * 80)
    print("NoStall Good Pattern 学習検証")
    print("=" * 80)
    
    task_type = "create_mini"
    target = "github_mini"
    text = "GitHubMiniを追加したい。ポートは8412で"
    
    print(f"\nタスク: {task_type}")
    print(f"ターゲット: {target}")
    print(f"説明: {text}")
    
    # フェーズ1: 学習前（3回実行）
    print("\n" + "=" * 80)
    print("フェーズ1: 学習前（3回実行）")
    print("=" * 80)
    
    phase1_results = []
    for i in range(3):
        print(f"\n実行 {i+1}/3...")
        result = run_loop(task_type, target, text)
        if result:
            phase1_results.append(result)
            print(f"  ステップ数: {result.get('iterations', 0)}")
            print(f"  実行時間: {result.get('duration_ms', 0):.1f}ms")
            print(f"  ステータス: {result.get('final_status', 'unknown')}")
        time.sleep(1)
    
    phase1_stats = analyze_results(phase1_results)
    print("\nフェーズ1 統計:")
    print(f"  平均ステップ数: {phase1_stats.get('avg_steps', 0):.1f}")
    print(f"  平均実行時間: {phase1_stats.get('avg_duration_ms', 0):.1f}ms")
    print(f"  成功率: {phase1_stats.get('success_rate', 0.0):.1%}")
    print(f"  パターン使用率: {phase1_stats.get('pattern_usage_rate', 0.0):.1%}")
    
    # パターン分析を実行
    print("\n" + "=" * 80)
    print("パターン分析を実行中...")
    print("=" * 80)
    
    import subprocess
    try:
        subprocess.run(["python", "analyze_patterns.py"], check=True, timeout=30)
    except Exception as e:
        print(f"パターン分析の実行に失敗: {e}")
    
    # フェーズ2: 学習後（3回実行）
    print("\n" + "=" * 80)
    print("フェーズ2: 学習後（3回実行）")
    print("=" * 80)
    
    phase2_results = []
    for i in range(3):
        print(f"\n実行 {i+1}/3...")
        result = run_loop(task_type, target, text)
        if result:
            phase2_results.append(result)
            print(f"  ステップ数: {result.get('iterations', 0)}")
            print(f"  実行時間: {result.get('duration_ms', 0):.1f}ms")
            print(f"  ステータス: {result.get('final_status', 'unknown')}")
        time.sleep(1)
    
    phase2_stats = analyze_results(phase2_results)
    print("\nフェーズ2 統計:")
    print(f"  平均ステップ数: {phase2_stats.get('avg_steps', 0):.1f}")
    print(f"  平均実行時間: {phase2_stats.get('avg_duration_ms', 0):.1f}ms")
    print(f"  成功率: {phase2_stats.get('success_rate', 0.0):.1%}")
    print(f"  パターン使用率: {phase2_stats.get('pattern_usage_rate', 0.0):.1%}")
    
    # 比較
    print("\n" + "=" * 80)
    print("比較結果")
    print("=" * 80)
    
    steps_diff = phase2_stats.get('avg_steps', 0) - phase1_stats.get('avg_steps', 0)
    duration_diff = phase2_stats.get('avg_duration_ms', 0) - phase1_stats.get('avg_duration_ms', 0)
    pattern_diff = phase2_stats.get('pattern_usage_rate', 0.0) - phase1_stats.get('pattern_usage_rate', 0.0)
    
    print(f"ステップ数の変化: {phase1_stats.get('avg_steps', 0):.1f} → {phase2_stats.get('avg_steps', 0):.1f} ({steps_diff:+.1f})")
    print(f"実行時間の変化: {phase1_stats.get('avg_duration_ms', 0):.1f}ms → {phase2_stats.get('avg_duration_ms', 0):.1f}ms ({duration_diff:+.1f}ms)")
    print(f"パターン使用率の変化: {phase1_stats.get('pattern_usage_rate', 0.0):.1%} → {phase2_stats.get('pattern_usage_rate', 0.0):.1%} ({pattern_diff:+.1%})")
    
    if steps_diff < 0:
        print("\n✅ ステップ数が減少しました（最適化が効いています）")
    if duration_diff < 0:
        print("✅ 実行時間が短縮されました（最適化が効いています）")
    if pattern_diff > 0:
        print("✅ パターン使用率が向上しました（Good Pattern が使われています）")
    
    print("\n" + "=" * 80)
    print("検証完了")
    print("=" * 80)

if __name__ == "__main__":
    main()




