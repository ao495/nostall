"""
test_zerotoken_v2.py
ZeroToken v2 の動作確認スクリプト

使用方法:
1. USE_ZERO_TOKEN_V2=true でCommanderを起動
2. このスクリプトを実行して、ZeroToken v2統計を確認
"""
import json
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.loop_logger import LoopLogger

def check_zerotoken_v2_stats():
    """ZeroToken v2統計を確認"""
    logger = LoopLogger()
    loops = logger.get_recent_loops(limit=100)
    
    zero_token_data = []
    for loop in loops:
        metadata = loop.get("metadata", {})
        zero_token_stats = metadata.get("zero_token_stats")
        if zero_token_stats:
            zero_token_data.append({
                "loop_id": loop.get("loop_id", "unknown"),
                "task_type": loop.get("task_type", "unknown"),
                "routing_profile": metadata.get("routing_profile", "unknown"),
                **zero_token_stats
            })
    
    if not zero_token_data:
        print("[WARNING] ZeroToken v2統計データが見つかりません。")
        print("   USE_ZERO_TOKEN_V2=true でCommanderを起動し、ループを実行してください。")
        return
    
    print(f"[OK] ZeroToken v2統計データ: {len(zero_token_data)}件")
    print()
    
    # 全体統計
    total_original = sum(d["original_tokens"] for d in zero_token_data)
    total_compressed = sum(d["compressed_tokens"] for d in zero_token_data)
    total_saved = sum(d.get("saved_tokens", 0) for d in zero_token_data)
    avg_saving = sum(d["saving_ratio"] for d in zero_token_data) / len(zero_token_data)
    
    print("[全体統計]")
    print(f"  平均削減率: {avg_saving*100:.1f}%")
    print(f"  総元トークン数: {total_original:,}")
    print(f"  総圧縮トークン数: {total_compressed:,}")
    print(f"  総削減トークン数: {total_saved:,}")
    print()
    
    # タスクタイプ別統計
    task_type_stats = {}
    for d in zero_token_data:
        task_type = d["task_type"]
        if task_type not in task_type_stats:
            task_type_stats[task_type] = {
                "count": 0,
                "total_saving_ratio": 0.0,
                "total_original": 0,
                "total_compressed": 0,
            }
        task_type_stats[task_type]["count"] += 1
        task_type_stats[task_type]["total_saving_ratio"] += d["saving_ratio"]
        task_type_stats[task_type]["total_original"] += d["original_tokens"]
        task_type_stats[task_type]["total_compressed"] += d["compressed_tokens"]
    
    print("[タスクタイプ別統計]")
    for task_type, stats in task_type_stats.items():
        avg_saving = stats["total_saving_ratio"] / stats["count"]
        print(f"  {task_type}:")
        print(f"    実行回数: {stats['count']}")
        print(f"    平均削減率: {avg_saving*100:.1f}%")
        print(f"    平均元トークン数: {stats['total_original']/stats['count']:.0f}")
        print(f"    平均圧縮トークン数: {stats['total_compressed']/stats['count']:.0f}")
    print()
    
    # プロファイル別統計
    profile_stats = {}
    for d in zero_token_data:
        profile = d.get("routing_profile", "unknown")
        if profile not in profile_stats:
            profile_stats[profile] = {
                "count": 0,
                "total_saving_ratio": 0.0,
            }
        profile_stats[profile]["count"] += 1
        profile_stats[profile]["total_saving_ratio"] += d["saving_ratio"]
    
    if len(profile_stats) > 1 or (len(profile_stats) == 1 and list(profile_stats.keys())[0] != "unknown"):
        print("[ルーティングプロファイル別統計]")
        for profile, stats in profile_stats.items():
            avg_saving = stats["total_saving_ratio"] / stats["count"]
            print(f"  {profile}:")
            print(f"    実行回数: {stats['count']}")
            print(f"    平均削減率: {avg_saving*100:.1f}%")
        print()
    
    # 最新5件の詳細
    print("[最新5件の詳細]")
    for i, d in enumerate(zero_token_data[-5:], 1):
        print(f"  {i}. Loop ID: {d['loop_id'][:16]}...")
        print(f"     タスクタイプ: {d['task_type']}")
        print(f"     プロファイル: {d.get('routing_profile', 'unknown')}")
        print(f"     削減率: {d['saving_ratio']*100:.1f}%")
        print(f"     元トークン数: {d['original_tokens']:,} → 圧縮トークン数: {d['compressed_tokens']:,}")
        print()

if __name__ == "__main__":
    check_zerotoken_v2_stats()

