# no_stall/scripts/test_patterndetect_mini.py

from pathlib import Path
import sys
import json

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.mini_services.patterndetect_mini import PatternLoader, PatternDetectMini, _print_summary


def main() -> None:
    base = Path(__file__).resolve().parents[2]  # no_stall_ai
    loader = PatternLoader(base_dir=base)

    print("=" * 60)
    print("PatternDetect Mini - STEP1 & STEP2 Test")
    print("=" * 60)
    print(f"Base directory: {base}")
    print(f"Logs directory: {loader.logs_dir}")
    print(f"DB path: {loader.db_path}")
    print()

    # STEP1: タイムライン読み込み
    print("=" * 60)
    print("STEP1: タイムライン読み込み")
    print("=" * 60)
    recent = loader.load_recent(30)
    today = loader.load_today()

    _print_summary(recent, "直近30件")
    print()
    _print_summary(today, "今日のログ")
    print()

    # STEP2: パターン抽出
    print("=" * 60)
    print("STEP2: パターン抽出エンジン")
    print("=" * 60)
    mini = PatternDetectMini(base_dir=base)
    result = mini.analyze(n=50)
    
    print(f"総イベント数: {result['summary']['total_events']}")
    print(f"期間: {result['summary']['from']} ～ {result['summary']['to']}")
    print()
    
    patterns = result['patterns']
    
    print(f"ループパターン: {len(patterns['loop_patterns'])}件")
    for lp in patterns['loop_patterns'][:3]:
        print(f"  - {lp['event_type']} x{lp['count']}")
    
    print(f"\nストレスポイント: {len(patterns['stress_points'])}件")
    for sp in patterns['stress_points'][:3]:
        print(f"  - {sp['start_ts']} (エラー:{sp['errors']}, ナビ:{sp['navigation']})")
    
    print(f"\n行動パス長: {len(patterns['behavior_path'])}ステップ")
    if patterns['behavior_path']:
        print(f"  最初の5ステップ: {' -> '.join(patterns['behavior_path'][:5])}")
    
    print(f"\n異常パターン: {len(patterns['anomalies'])}件")
    for anom in patterns['anomalies'][:3]:
        print(f"  - {anom['category']}: {anom['message']}")
    
    print(f"\n時間帯パターン:")
    time_patterns = patterns['time_patterns']
    for hour in sorted(time_patterns.keys()):
        print(f"  {hour:02d}時: {time_patterns[hour]}件")
    
    print(f"\nMiniシーケンス: {len(patterns['mini_sequences'])}件")
    for seq in patterns['mini_sequences'][:3]:
        print(f"  - {' -> '.join(seq)}")
    
    # STEP3-A1: 改善案表示
    print()
    print("=" * 60)
    print("STEP3-A1: 改善案ジェネレーター")
    print("=" * 60)
    suggestions = result.get('suggestions', [])
    print(f"改善案数: {len(suggestions)}件")
    print()
    
    for i, sug in enumerate(suggestions, 1):
        priority_icon = {
            "high": "[HIGH]",
            "medium": "[MED]",
            "low": "[LOW]"
        }.get(sug.get('priority', 'low'), "[?]")
        
        print(f"{i}. {priority_icon} {sug.get('type', 'unknown')}")
        print(f"   理由: {sug.get('reason', 'N/A')}")
        print(f"   詳細: {sug.get('detail', 'N/A')}")
        print()


if __name__ == "__main__":
    main()

