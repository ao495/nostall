"""
Clarify優遇の効果を確認するスクリプト
0.15〜0.17帯のClarify派生パターンを確認
"""
from no_stall.pattern_registry import PatternRegistry

def check_clarify_candidates():
    """Clarify優遇の効果を確認"""
    registry = PatternRegistry()
    
    print("\n=== [Clarify優遇効果確認] ===")
    
    # 全パターンを取得
    all_patterns = list(registry.patterns.values())
    
    # Clarify派生パターンを抽出
    clarify_patterns = []
    for pattern in all_patterns:
        step_seq = pattern.get("step_sequence", [])
        step_seq_str = '-'.join(step_seq).lower()
        if "clarify" in step_seq_str:
            clarify_patterns.append(pattern)
    
    print(f"\nClarify派生パターン総数: {len(clarify_patterns)}件")
    
    # 0.15〜0.17帯のClarify派生パターンを抽出
    candidates = []
    for pattern in clarify_patterns:
        success_rate = pattern.get("success_rate", 0.0)
        is_good = pattern.get("is_good_pattern", False)
        
        # 0.15〜0.17帯で、まだGoodPatternでないもの
        if 0.15 <= success_rate < 0.18 and not is_good:
            candidates.append(pattern)
    
    print(f"\n0.15〜0.17帯のClarify派生候補: {len(candidates)}件")
    
    if candidates:
        print("\n=== [候補パターン詳細] ===")
        candidates.sort(key=lambda x: x.get("success_rate", 0.0), reverse=True)
        for i, pattern in enumerate(candidates[:10], 1):
            step_seq = pattern.get("step_sequence", [])
            success_rate = pattern.get("success_rate", 0.0)
            exec_count = pattern.get("execution_count", 0)
            adjusted_rate = success_rate * 1.05
            
            print(f"\n{i}. {step_seq}")
            print(f"   success_rate: {success_rate:.3f}")
            print(f"   優遇後: {adjusted_rate:.3f} (閾値0.16を{'超える' if adjusted_rate > 0.16 else '超えない'})")
            print(f"   execution_count: {exec_count}")
    else:
        print("\n[警告] 0.15〜0.17帯のClarify派生候補が見つかりませんでした")
        print("   → より低い帯域を確認します...")
        
        # 0.10〜0.15帯を確認
        lower_candidates = []
        for pattern in clarify_patterns:
            success_rate = pattern.get("success_rate", 0.0)
            is_good = pattern.get("is_good_pattern", False)
            
            if 0.10 <= success_rate < 0.15 and not is_good:
                lower_candidates.append(pattern)
        
        print(f"\n0.10〜0.15帯のClarify派生候補: {len(lower_candidates)}件")
        if lower_candidates:
            lower_candidates.sort(key=lambda x: x.get("success_rate", 0.0), reverse=True)
            print("\n=== [下位候補パターン詳細] ===")
            for i, pattern in enumerate(lower_candidates[:5], 1):
                step_seq = pattern.get("step_sequence", [])
                success_rate = pattern.get("success_rate", 0.0)
                exec_count = pattern.get("execution_count", 0)
                adjusted_rate = success_rate * 1.05
                
                print(f"\n{i}. {step_seq}")
                print(f"   success_rate: {success_rate:.3f}")
                print(f"   優遇後: {adjusted_rate:.3f} (閾値0.16を{'超える' if adjusted_rate > 0.16 else '超えない'})")
                print(f"   execution_count: {exec_count}")

if __name__ == "__main__":
    check_clarify_candidates()



