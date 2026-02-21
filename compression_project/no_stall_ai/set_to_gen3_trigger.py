#!/usr/bin/env python
"""
Set observation_cycle_count to 29 to trigger Gen-3 on next cycle
"""
import json
from pathlib import Path

state_file = Path("nostall_os/state/learning_state.json")

# Load
with open(state_file, encoding='utf-8') as f:
    ls = json.load(f)

current = ls.get("observation_cycle_count", 0)
print(f"[Current] observation_cycle_count: {current}")

# Set to 29 (will become 30 on next _execute_gen7_law_evolution call)
target = 29
ls["observation_cycle_count"] = target

# Save
with open(state_file, 'w', encoding='utf-8') as f:
    json.dump(ls, f, ensure_ascii=False, indent=2)

print(f"[Updated] observation_cycle_count: {target}")
print()
print("次の cycle 実行時に Gen-7 Generation 3 が発火します！")
print()
print("Command: python run_observation_cycle.py")
