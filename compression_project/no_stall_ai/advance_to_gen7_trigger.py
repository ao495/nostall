#!/usr/bin/env python
"""
Direct Gen-7 trigger without running full observation cycles.
This forces observation_cycle_count to 20, 30, etc. to trigger Gen-7.
"""
import json
from pathlib import Path
import sys
from gen7_law_evolver import Gen7LawEvolver

state_file = Path("nostall_os/state/learning_state.json")
state_dir = Path("nostall_os/state")

# Load state
with open(state_file, encoding='utf-8') as f:
    ls = json.load(f)

current_obs = ls.get("observation_cycle_count", 0)
print(f"[Current] observation_cycle_count: {current_obs}")

# Increment to next multiple of 10
next_trigger = ((current_obs // 10) + 1) * 10
print(f"[Target] Next Gen-7 trigger: {next_trigger}")

# Set observation_cycle_count to one before the trigger
ls["observation_cycle_count"] = next_trigger - 1

# Save
with open(state_file, 'w', encoding='utf-8') as f:
    json.dump(ls, f, ensure_ascii=False, indent=2)

print(f"[Updated] observation_cycle_count: {next_trigger - 1}")
print(f"\nWhen next cycle runs, Gen-7 will fire at {next_trigger}")
print("\nNow run: python run_observation_cycle.py")
print("And Gen-7 Generation will trigger automatically!")
