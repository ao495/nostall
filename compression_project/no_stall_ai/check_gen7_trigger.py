#!/usr/bin/env python
"""Debug observation cycle count progression"""
import json
from pathlib import Path

state_file = Path("nostall_os/state/learning_state.json")

# Read current state
if state_file.exists():
    with open(state_file, encoding='utf-8') as f:
        ls = json.load(f)
    
    obs_count = ls.get("observation_cycle_count", 0)
    print(f"Current observation_cycle_count: {obs_count}")
    print(f"Will fire Gen-7 at: {obs_count + (10 - obs_count % 10)} (next multiple of 10)")
    
    # Check if Gen-7 would fire next
    if (obs_count + 1) % 10 == 0:
        print("⚠️  GEN-7 WILL FIRE ON NEXT CYCLE!")
    else:
        cycles_until_gen2 = 10 - (obs_count % 10)
        print(f"Cycles remaining until Gen-2: {cycles_until_gen2}")
else:
    print("learning_state.json not found!")
