"""
GoodPattern数の詳細確認
"""
from no_stall.pattern_registry import PatternRegistry

def check_good_pattern_count():
    """GoodPattern数の詳細確認"""
    registry = PatternRegistry()
    
    print("\n=== [GoodPattern数の詳細確認] ===")
    
    # 全パターンを取得
    all_patterns = list(registry.patterns.values())
    
    print(f"\n全パターン数: {len(all_patterns)}件")
    
    # is_good_pattern=Trueのパターンを抽出
    good_patterns = [p for p in all_patterns if p.get("is_good_pattern", False)]
    
    print(f"is_good_pattern=Trueのパターン数: {len(good_patterns)}件")
    
    # Clarify派生のGoodPatternを抽出
    clarify_good = []
    for pattern in good_patterns:
        step_seq = pattern.get("step_sequence", [])
        step_seq_str = '-'.join(step_seq).lower()
        if "clarify" in step_seq_str:
            clarify_good.append(pattern)
    
    print(f"Clarify派生のGoodPattern数: {len(clarify_good)}件")
    
    # 0.16〜0.18帯のパターンを抽出
    band_16_18 = []
    for pattern in all_patterns:
        success_rate = pattern.get("success_rate", 0.0)
        is_good = pattern.get("is_good_pattern", False)
        if 0.16 <= success_rate < 0.18 and not is_good:
            band_16_18.append(pattern)
    
    print(f"0.16〜0.18帯の候補パターン数: {len(band_16_18)}件")
    
    # Clarify派生で0.15〜0.17帯のパターンを抽出
    clarify_candidates = []
    for pattern in all_patterns:
        step_seq = pattern.get("step_sequence", [])
        step_seq_str = '-'.join(step_seq).lower()
        success_rate = pattern.get("success_rate", 0.0)
        is_good = pattern.get("is_good_pattern", False)
        
        if "clarify" in step_seq_str and 0.15 <= success_rate < 0.17 and not is_good:
            adjusted_rate = success_rate * 1.05
            clarify_candidates.append({
                "pattern": pattern,
                "adjusted_rate": adjusted_rate,
                "would_be_good": adjusted_rate > 0.16
            })
    
    print(f"\nClarify派生で0.15〜0.17帯の候補: {len(clarify_candidates)}件")
    if clarify_candidates:
        print("\n=== [候補パターン詳細] ===")
        clarify_candidates.sort(key=lambda x: x["adjusted_rate"], reverse=True)
        for i, cand in enumerate(clarify_candidates[:10], 1):
            pattern = cand["pattern"]
            step_seq = pattern.get("step_sequence", [])
            success_rate = pattern.get("success_rate", 0.0)
            adjusted_rate = cand["adjusted_rate"]
            would_be_good = cand["would_be_good"]
            
            print(f"\n{i}. {step_seq}")
            print(f"   success_rate: {success_rate:.3f}")
            print(f"   優遇後: {adjusted_rate:.3f} ({'GoodPattern化可能' if would_be_good else '閾値未満'})")
    
    # GoodPatternの詳細
    print(f"\n=== [GoodPattern詳細] ===")
    good_patterns.sort(key=lambda x: x.get("success_rate", 0.0), reverse=True)
    for i, pattern in enumerate(good_patterns[:10], 1):
        step_seq = pattern.get("step_sequence", [])
        success_rate = pattern.get("success_rate", 0.0)
        exec_count = pattern.get("execution_count", 0)
        print(f"{i}. {step_seq}")
        print(f"   success_rate: {success_rate:.3f}, execution_count: {exec_count}")

if __name__ == "__main__":
    check_good_pattern_count()



