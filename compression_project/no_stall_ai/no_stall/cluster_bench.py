"""
cluster_bench.py
クラスタベンチマークツール

Commander → Mini 呼び出しの性能を測定し、クラスタプロファイルの違いを可視化します。
"""
import argparse
import time
import requests
import statistics
from typing import List, Dict, Any

HUB_URL = "http://127.0.0.1:8100"
COMMANDER_URL = "http://127.0.0.1:8200/commander/relay"


def run_single_job():
    """1回だけ Commander に summarize を投げる"""
    try:
        start = time.time()
        resp = requests.post(
            COMMANDER_URL,
            json={"text": "速度テスト", "operation": "summarize"},
            timeout=30
        )
        latency = (time.time() - start) * 1000
        ok = (resp.status_code == 200 and resp.json().get("status") == "ok")
        return ok, latency
    except Exception:
        return False, 9999


def run_benchmark(loops: int, profile_name: str = ""):
    """
    ベンチマークを実行
    
    Parameters
    ----------
    loops : int
        実行回数
    profile_name : str
        プロファイル名（表示用）
    
    Returns
    -------
    dict
        ベンチマーク結果
    """
    results = []
    successes = 0
    failures = 0

    profile_label = f" [{profile_name}]" if profile_name else ""
    print(f"=== Cluster Bench Start{profile_label} ({loops} loops) ===")

    for i in range(loops):
        ok, latency = run_single_job()
        results.append(latency)
        if ok:
            successes += 1
        else:
            failures += 1
        
        if (i + 1) % 10 == 0:
            print(f"  {i + 1}/{loops} done...")

    print(f"\n=== Cluster Bench Finished{profile_label} ===")
    print(f"Success: {successes}")
    print(f"Fail   : {failures}")
    if results:
        print(f"Avg latency: {statistics.mean(results):.2f} ms")
        print(f"Median latency: {statistics.median(results):.2f} ms")
        print(f"Max latency: {max(results):.2f} ms")
        print(f"Min latency: {min(results):.2f} ms")
        
        # 標準偏差も追加
        if len(results) > 1:
            print(f"Std dev: {statistics.stdev(results):.2f} ms")
    else:
        print("No results collected")

    return {
        "profile": profile_name,
        "success": successes,
        "fail": failures,
        "avg_latency": statistics.mean(results) if results else 0.0,
        "median_latency": statistics.median(results) if results else 0.0,
        "max_latency": max(results) if results else 0.0,
        "min_latency": min(results) if results else 0.0,
        "std_dev": statistics.stdev(results) if len(results) > 1 else 0.0,
    }


def run_all_profiles(loops: int):
    """
    全プロファイルでベンチマークを実行（総合ベンチモード）
    
    Parameters
    ----------
    loops : int
        各プロファイルでの実行回数
    """
    profiles = [
        ("speed", "スピード重視"),
        ("stable", "安定重視"),
        ("train", "新人育成")
    ]
    
    all_results = []
    
    print("=" * 60)
    print("🚀 Cluster Bench: 総合ベンチモード")
    print(f"各プロファイルで {loops} 回実行します")
    print("=" * 60)
    print()
    
    for profile_mode, profile_label in profiles:
        # プロファイルを切り替え
        try:
            resp = requests.post(f"{HUB_URL}/cluster/set_profile?mode={profile_mode}", timeout=5)
            if resp.status_code == 200:
                print(f"✅ プロファイル切り替え: {profile_label} ({profile_mode})")
            else:
                print(f"⚠️  プロファイル切り替え失敗: {profile_mode}")
        except Exception as e:
            print(f"❌ プロファイル切り替えエラー: {e}")
            continue
        
        # 少し待機してプロファイルが反映されるのを待つ
        time.sleep(1)
        
        # ベンチマーク実行
        result = run_benchmark(loops, profile_label)
        all_results.append(result)
        
        # プロファイル間で区切りを入れる
        print()
        print("-" * 60)
        print()
        
        # 次のプロファイル前に少し待機
        time.sleep(2)
    
    # 総合結果を表示
    print("=" * 60)
    print("📊 総合結果比較")
    print("=" * 60)
    print()
    
    # テーブル形式で表示
    print(f"{'プロファイル':<15} {'成功率':<10} {'平均(ms)':<12} {'中央値(ms)':<12} {'最大(ms)':<10}")
    print("-" * 60)
    
    for result in all_results:
        profile = result["profile"]
        success_rate = (result["success"] / loops * 100) if loops > 0 else 0.0
        avg_latency = result["avg_latency"]
        median_latency = result["median_latency"]
        max_latency = result["max_latency"]
        
        print(
            f"{profile:<15} "
            f"{success_rate:>6.1f}%   "
            f"{avg_latency:>10.2f}   "
            f"{median_latency:>10.2f}   "
            f"{max_latency:>8.2f}"
        )
    
    print()
    print("=" * 60)
    
    # 最速プロファイルを判定
    if all_results:
        fastest = min(all_results, key=lambda x: x["avg_latency"])
        print(f"🏆 最速プロファイル: {fastest['profile']} (平均 {fastest['avg_latency']:.2f}ms)")
        
        # 最も安定したプロファイルを判定（標準偏差が最小）
        most_stable = min(all_results, key=lambda x: x["std_dev"])
        print(f"📈 最も安定したプロファイル: {most_stable['profile']} (標準偏差 {most_stable['std_dev']:.2f}ms)")
        
        # 最高成功率のプロファイルを判定
        best_success = max(all_results, key=lambda x: x["success"])
        success_rate = (best_success["success"] / loops * 100) if loops > 0 else 0.0
        print(f"✅ 最高成功率プロファイル: {best_success['profile']} ({success_rate:.1f}%)")
    
    print("=" * 60)
    
    return all_results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="クラスタベンチマークツール - Commander → Mini 呼び出しの性能を測定"
    )
    parser.add_argument(
        "--loops",
        type=int,
        default=20,
        help="実行回数（デフォルト: 20）"
    )
    parser.add_argument(
        "--mode",
        type=str,
        default="speed",
        choices=["speed", "stable", "train"],
        help="クラスタプロファイル（speed/stable/train）"
    )
    parser.add_argument(
        "--auto-all",
        action="store_true",
        help="全プロファイルで自動ベンチマーク実行（総合ベンチモード）"
    )
    
    args = parser.parse_args()

    if args.auto_all:
        # 総合ベンチモード
        run_all_profiles(args.loops)
    else:
        # 単一プロファイルモード
        print(f"[INFO] Switching cluster profile to: {args.mode}")
        try:
            resp = requests.post(f"{HUB_URL}/cluster/set_profile?mode={args.mode}", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                print(f"[INFO] Profile set: {data.get('current_profile')} - {data.get('description')}")
            else:
                print(f"[WARNING] Failed to set profile: {resp.status_code}")
        except Exception as e:
            print(f"[ERROR] Failed to set profile: {e}")
            print("[WARNING] Continuing with current profile...")
        
        print()
        run_benchmark(args.loops, args.mode)

