"""
check_pattern_registry.py
Pattern Registryの詳細を確認
"""
import json
from pathlib import Path

registry_path = Path("pattern_registry.json")
if not registry_path.exists():
    print("[ERROR] pattern_registry.jsonが見つかりません")
    exit(1)

registry = json.loads(registry_path.read_text(encoding="utf-8"))

print(f"[Pattern Registry詳細]")
print(f"登録パターン数: {len(registry)}\n")

for hash_key, pattern in list(registry.items())[:10]:
    seq = " -> ".join(pattern.get("step_sequence", []))
    success_rate = pattern.get("success_rate", 0.0)
    execution_count = pattern.get("execution_count", 0)
    is_good = pattern.get("is_good_pattern", False)
    
    print(f"  {hash_key[:12]}...: {seq}")
    print(f"    success_rate={success_rate:.3f}, execution_count={execution_count}")
    print(f"    is_good_pattern={is_good}")
    print(f"    → GoodPattern条件: success_rate > 0.35 = {success_rate > 0.35}")
    print()



