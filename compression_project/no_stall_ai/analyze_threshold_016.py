"""
閾値0.16の効果確認スクリプト（504件時点）
"""
from no_stall.pattern_registry import PatternRegistry

def main():
    registry = PatternRegistry()
    good = registry.get_good_patterns()
    
    print("\n=== [閾値0.16の効果確認] ===")
    print(f"GoodPattern数: {len(good)}件")
    
    print(f"\n=== [GoodPattern一覧（success_rate順）] ===")
    good_sorted = sorted(good, key=lambda x: x.get('success_rate', 0), reverse=True)
    for i, p in enumerate(good_sorted, 1):
        seq = p.get('step_sequence', [])
        rate = p.get('success_rate', 0)
        count = p.get('execution_count', 0)
        print(f"{i}. {seq}")
        print(f"   success_rate: {rate:.3f}, execution_count: {count}")
    
    print(f"\n=== [Clarify系パターン] ===")
    clarify = [p for p in good if 'clarify' in str(p.get('step_sequence', '')).lower()]
    print(f"Clarify系GoodPattern: {len(clarify)}件")
    for i, p in enumerate(clarify, 1):
        seq = p.get('step_sequence', [])
        rate = p.get('success_rate', 0)
        print(f"{i}. {seq} (success_rate: {rate:.3f})")
    
    print(f"\n=== [success_rate 0.16〜0.18帯のパターン] ===")
    mid_range = [
        p for p in registry.patterns.values()
        if 0.16 <= p.get('success_rate', 0) < 0.18
        and not p.get('is_bad_pattern', False)
    ]
    print(f"0.16〜0.18帯のパターン: {len(mid_range)}件")
    for i, p in enumerate(mid_range[:10], 1):
        seq = p.get('step_sequence', [])
        rate = p.get('success_rate', 0)
        is_good = p.get('is_good_pattern', False)
        print(f"{i}. {seq} (success_rate: {rate:.3f}, is_good: {is_good})")
    
    print(f"\n=== [全パターン（success_rate順、上位20件）] ===")
    all_sorted = sorted(
        registry.patterns.values(),
        key=lambda x: x.get('success_rate', 0),
        reverse=True
    )[:20]
    for i, p in enumerate(all_sorted, 1):
        seq = p.get('step_sequence', [])
        rate = p.get('success_rate', 0)
        is_good = p.get('is_good_pattern', False)
        is_bad = p.get('is_bad_pattern', False)
        status = "GOOD" if is_good else ("BAD" if is_bad else "候補")
        print(f"{i}. {seq}")
        print(f"   success_rate: {rate:.3f}, status: {status}")

if __name__ == "__main__":
    main()



