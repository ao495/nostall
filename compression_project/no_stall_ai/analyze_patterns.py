"""
analyze_patterns.py
Pattern Analysis Script - ループログを分析してパターンを抽出

コマンドラインから実行して、ループログを分析し、Good Pattern を自動登録
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.loop_analyzer import LoopAnalyzer
from no_stall.pattern_registry import PatternRegistry

def main():
    print("=" * 80)
    print("NoStall Pattern Analyzer")
    print("=" * 80)
    
    analyzer = LoopAnalyzer()
    registry = PatternRegistry()
    
    # ループを分析
    print("\n[1] ループログを分析中...")
    result = analyzer.analyze_loops(limit=100, auto_register_patterns=True)
    
    print(f"  総ループ数: {result['total_loops']}")
    print(f"  見つかったパターン: {result['patterns_found']}")
    print(f"  登録されたパターン: {result.get('registered_patterns', 0)}")
    
    # Good Pattern を自動マーク
    print("\n[2] Good Pattern を自動マーク中...")
    marked = registry.auto_mark_good_patterns(
        min_success_rate=0.8,
        min_execution_count=3,
        max_avg_duration_ms=2000.0,  # 2秒以内
        min_avg_confidence=0.85,
    )
    
    print(f"  マークされた Good Pattern: {len(marked)}")
    
    # Good Pattern を表示
    print("\n[3] Good Pattern 一覧:")
    good_patterns = registry.get_good_patterns()
    if good_patterns:
        for i, pattern in enumerate(good_patterns, 1):
            print(f"\n  Pattern {i}:")
            print(f"    シーケンス: {' → '.join(pattern['step_sequence'])}")
            print(f"    成功率: {pattern['success_rate']:.1%}")
            print(f"    平均実行時間: {pattern['avg_duration_ms']:.1f}ms")
            print(f"    平均Confidence: {pattern['avg_confidence']:.2f}")
            print(f"    実行回数: {pattern['execution_count']}")
    else:
        print("  Good Pattern はまだありません")
    
    # 警告を検出
    print("\n[4] 警告を検出中...")
    loops = analyzer.loop_logger.get_recent_loops(limit=50)
    warnings = analyzer.detect_warnings(
        loops,
        max_duration_ms=5000.0,
        max_step_count=10,
        min_confidence_threshold=0.5,
    )
    
    if warnings:
        print(f"  警告が検出されたループ: {len(warnings)}")
        for warning in warnings[:5]:  # 最初の5つだけ表示
            print(f"\n  Loop ID: {warning['loop_id']}")
            for w in warning['warnings']:
                print(f"    - {w['type']}: {w['message']}")
    else:
        print("  警告はありません")
    
    print("\n" + "=" * 80)
    print("分析完了")
    print("=" * 80)

if __name__ == "__main__":
    main()

