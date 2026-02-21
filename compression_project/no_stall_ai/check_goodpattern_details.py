"""
check_goodpattern_details.py
GoodPatternの詳細を確認
"""
import json
from pathlib import Path

registry_path = Path("pattern_registry.json")
if not registry_path.exists():
    print("[ERROR] pattern_registry.jsonが見つかりません")
    exit(1)

registry = json.loads(registry_path.read_text(encoding="utf-8"))

print("="*70)
print("[確認] GoodPattern詳細")
print("="*70)

good_patterns = []
for pattern in registry.values():
    if isinstance(pattern, dict) and pattern.get("is_good_pattern", False):
        good_patterns.append(pattern)

print(f"\nGoodPattern数: {len(good_patterns)}件\n")

if good_patterns:
    print("[GoodPattern一覧]")
    for i, p in enumerate(good_patterns, 1):
        seq = p.get("step_sequence", [])
        seq_str = " -> ".join(seq) if isinstance(seq, list) else str(seq)
        print(f"\n{i}. {seq_str}")
        print(f"   success_rate: {p.get('success_rate', 0.0):.3f}")
        print(f"   execution_count: {p.get('execution_count', 0)}")
        print(f"   is_good_pattern: {p.get('is_good_pattern', False)}")
        
        # [success] suffixの確認
        has_success = any("[success]" in str(s) for s in (seq if isinstance(seq, list) else [seq]))
        print(f"   [success] suffix: {has_success}")
else:
    print("[INFO] GoodPatternが見つかりません")

# success_rateが0.2以上のパターンも確認
print("\n" + "="*70)
print("[確認] success_rate >= 0.2 のパターン")
print("="*70)

high_success_patterns = []
for pattern in registry.values():
    if isinstance(pattern, dict):
        success_rate = pattern.get("success_rate", 0.0)
        if success_rate >= 0.2:
            high_success_patterns.append((pattern, success_rate))

high_success_patterns.sort(key=lambda x: x[1], reverse=True)

print(f"\nsuccess_rate >= 0.2 のパターン数: {len(high_success_patterns)}件\n")

for i, (p, rate) in enumerate(high_success_patterns[:10], 1):
    seq = p.get("step_sequence", [])
    seq_str = " -> ".join(seq) if isinstance(seq, list) else str(seq)
    is_good = p.get("is_good_pattern", False)
    print(f"{i}. {seq_str}")
    print(f"   success_rate: {rate:.3f}, is_good_pattern: {is_good}")

print("\n" + "="*70)



