"""
Commander ELOリセットスクリプト

A/B/C のELOを1000にリセットして、人格差を純粋に見える状態にする
"""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))

from no_stall.commander_stats import STATS_FILE

print("=" * 60)
print("Commander ELOリセット")
print("=" * 60)

# 現在の統計を読み込む
if STATS_FILE.exists():
    print(f"\n現在の統計ファイル: {STATS_FILE}")
    current_data = json.loads(STATS_FILE.read_text(encoding="utf-8"))
    
    print("\n現在のELO:")
    for name, stats in current_data.items():
        elo = stats.get("elo_rating", 1000.0)
        success_count = stats.get("success_count", 0)
        failure_count = stats.get("failure_count", 0)
        print(f"  {name}: ELO={elo:.1f}, success={success_count}, failure={failure_count}")
    
    # リセット
    print("\nリセット中...")
    reset_data = {}
    for name, stats in current_data.items():
        reset_data[name] = {
            "name": name,
            "success_count": 0,
            "failure_count": 0,
            "elo_rating": 1000.0,
            "total_residual_sum": 0.0,
            "total_residual_count": 0,
            "win_streak": 0,
            "loss_streak": 0,
        }
    
    # 保存
    STATS_FILE.write_text(
        json.dumps(reset_data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    
    print("\nリセット完了:")
    for name, stats in reset_data.items():
        print(f"  {name}: ELO={stats['elo_rating']:.1f}, success={stats['success_count']}, failure={stats['failure_count']}")
    
    print("\n[SUCCESS] ELOリセット完了")
    print("  次回のテストで人格差が純粋に見えるようになります")
else:
    print(f"\n統計ファイルが見つかりません: {STATS_FILE}")
    print("  新規作成します...")
    
    # デフォルトデータを作成
    default_data = {
        "A": {
            "name": "A",
            "success_count": 0,
            "failure_count": 0,
            "elo_rating": 1000.0,
            "total_residual_sum": 0.0,
            "total_residual_count": 0,
            "win_streak": 0,
            "loss_streak": 0,
        },
        "B": {
            "name": "B",
            "success_count": 0,
            "failure_count": 0,
            "elo_rating": 1000.0,
            "total_residual_sum": 0.0,
            "total_residual_count": 0,
            "win_streak": 0,
            "loss_streak": 0,
        },
        "C": {
            "name": "C",
            "success_count": 0,
            "failure_count": 0,
            "elo_rating": 1000.0,
            "total_residual_sum": 0.0,
            "total_residual_count": 0,
            "win_streak": 0,
            "loss_streak": 0,
        },
    }
    
    STATS_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATS_FILE.write_text(
        json.dumps(default_data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    
    print("[SUCCESS] デフォルト統計ファイルを作成しました")

print("\n" + "=" * 60)



