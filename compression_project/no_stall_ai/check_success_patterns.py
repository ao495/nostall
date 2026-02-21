"""
check_success_patterns.py
[success] suffix付きパターンの詳細確認
"""
import json
from pathlib import Path

registry_path = Path("pattern_registry.json")
if not registry_path.exists():
    print("[ERROR] pattern_registry.jsonが見つかりません")
    exit(1)

registry = json.loads(registry_path.read_text(encoding="utf-8"))

print("="*70)
print("[検証] [success] suffix付きパターンの詳細")
print("="*70)

success_patterns = []
for hash_key, pattern in registry.items():
    seq = pattern.get("step_sequence", [])
    # step_sequenceがリストの場合と文字列の場合の両方に対応
    seq_str = " -> ".join(seq) if isinstance(seq, list) else str(seq)
    if seq and any("[success]" in str(s) for s in (seq if isinstance(seq, list) else [seq])):
        success_patterns.append({
            "hash": hash_key,
            "sequence": seq_str,
            "success_rate": pattern.get("success_rate", 0.0),
            "execution_count": pattern.get("execution_count", 0),
            "is_good": pattern.get("is_good_pattern", False),
        })

print(f"\n[success] suffix付きパターン数: {len(success_patterns)}\n")

if success_patterns:
    for i, p in enumerate(success_patterns, 1):
        print(f"{i}. {p['sequence']}")
        print(f"   hash: {p['hash'][:16]}...")
        print(f"   success_rate: {p['success_rate']:.3f}")
        print(f"   execution_count: {p['execution_count']}")
        print(f"   is_good_pattern: {p['is_good']}")
        if p['success_rate'] > 0.3 and not p['is_good']:
            print(f"   [WARNING] success_rate > 0.3 なのに is_good_pattern=False")
        print()
else:
    print("[INFO] [success] suffix付きパターンが見つかりません")

