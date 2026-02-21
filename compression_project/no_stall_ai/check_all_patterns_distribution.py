"""
全パターンの分布を確認するスクリプト
Clarify派生パターンの分布を詳細に確認
"""
from no_stall.pattern_registry import PatternRegistry

def check_all_patterns_distribution():
    """全パターンの分布を確認"""
    registry = PatternRegistry()
    
    print("\n=== [全パターン分布確認] ===")
    
    # 全パターンを取得
    all_patterns = list(registry.patterns.values())
    
    print(f"\n全パターン数: {len(all_patterns)}件")
    
    # Clarify派生パターンを抽出
    clarify_patterns = []
    non_clarify_patterns = []
    
    for pattern in all_patterns:
        step_seq = pattern.get("step_sequence", [])
        step_seq_str = '-'.join(step_seq).lower()
        if "clarify" in step_seq_str:
            clarify_patterns.append(pattern)
        else:
            non_clarify_patterns.append(pattern)
    
    print(f"\nClarify派生パターン: {len(clarify_patterns)}件")
    print(f"非Clarify派生パターン: {len(non_clarify_patterns)}件")
    
    # Clarify派生パターンのsuccess_rate分布
    print("\n=== [Clarify派生パターンのsuccess_rate分布] ===")
    clarify_patterns.sort(key=lambda x: x.get("success_rate", 0.0), reverse=True)
    
    for i, pattern in enumerate(clarify_patterns[:20], 1):
        step_seq = pattern.get("step_sequence", [])
        success_rate = pattern.get("success_rate", 0.0)
        exec_count = pattern.get("execution_count", 0)
        is_good = pattern.get("is_good_pattern", False)
        adjusted_rate = success_rate * 1.05
        
        status = "GOOD" if is_good else "候補"
        print(f"\n{i}. {step_seq}")
        print(f"   success_rate: {success_rate:.3f} ({status})")
        print(f"   優遇後: {adjusted_rate:.3f} (閾値0.16を{'超える' if adjusted_rate > 0.16 else '超えない'})")
        print(f"   execution_count: {exec_count}")
    
    # success_rate帯域別の集計
    print("\n=== [success_rate帯域別集計] ===")
    bands = {
        "0.20以上": [],
        "0.18-0.20": [],
        "0.16-0.18": [],
        "0.15-0.16": [],
        "0.10-0.15": [],
        "0.10未満": []
    }
    
    for pattern in clarify_patterns:
        success_rate = pattern.get("success_rate", 0.0)
        if success_rate >= 0.20:
            bands["0.20以上"].append(pattern)
        elif success_rate >= 0.18:
            bands["0.18-0.20"].append(pattern)
        elif success_rate >= 0.16:
            bands["0.16-0.18"].append(pattern)
        elif success_rate >= 0.15:
            bands["0.15-0.16"].append(pattern)
        elif success_rate >= 0.10:
            bands["0.10-0.15"].append(pattern)
        else:
            bands["0.10未満"].append(pattern)
    
    for band_name, patterns in bands.items():
        good_count = sum(1 for p in patterns if p.get("is_good_pattern", False))
        print(f"{band_name}: {len(patterns)}件 (GoodPattern: {good_count}件)")

if __name__ == "__main__":
    check_all_patterns_distribution()



