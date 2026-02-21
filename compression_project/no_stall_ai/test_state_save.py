#!/usr/bin/env python
"""Test if observation_cycle_count is being saved correctly"""
import json
from pathlib import Path

state_file = Path("nostall_os/state/learning_state.json")

# Load
with open(state_file, encoding='utf-8') as f:
    ls = json.load(f)

obs = ls.get("observation_cycle_count", 0)
print(f"[Before] observation_cycle_count: {obs}")

# Increment
ls["observation_cycle_count"] = obs + 1

# Save
with open(state_file, 'w', encoding='utf-8') as f:
    json.dump(ls, f, ensure_ascii=False, indent=2)

# Reload to verify
with open(state_file, encoding='utf-8') as f:
    ls2 = json.load(f)

obs2 = ls2.get("observation_cycle_count", 0)
print(f"[After] observation_cycle_count: {obs2}")

if obs2 == obs + 1:
    print("✅ Save/load cycle works!")
else:
    print("❌ Save/load cycle FAILED!")
