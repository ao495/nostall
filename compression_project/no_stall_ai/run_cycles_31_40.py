#!/usr/bin/env python
"""Run 10 cycles to trigger Gen-7 Generation 2"""
import json
from pathlib import Path
import subprocess
import sys

state_file = Path("nostall_os/state/learning_state.json")

def get_obs_count():
    """Get current observation cycle count"""
    try:
        with open(state_file, encoding='utf-8') as f:
            ls = json.load(f)
        return ls.get("observation_cycle_count", 0)
    except:
        return 0

def run_one_cycle():
    """Run one observation cycle"""
    result = subprocess.run(
        [sys.executable, "run_observation_cycle.py"],
        capture_output=True,
        timeout=300  # 5 minute timeout per cycle
    )
    return result.returncode == 0

print("[Cycles 31-40 Execution Loop]")
start_count = get_obs_count()
print(f"Starting observation_cycle_count: {start_count}")
print()

for i in range(1, 11):
    print(f"[Cycle {i}/10]", end=" ")
    if run_one_cycle():
        current = get_obs_count()
        print(f"✅ (obs_count: {current})", end="")
        
        # Check if Gen-2 fired
        try:
            with open(state_file, encoding='utf-8') as f:
                ls = json.load(f)
            gen7_log = ls.get("gen7_evolution_log", [])
            if len(gen7_log) > 1:  # More than Gen-0
                latest = gen7_log[-1]
                if latest.get("generation") == 2:
                    print(f" 🎉 GEN-2 FIRED!")
                    print(f"      Laws: {latest['laws_before']} → {latest['laws_after']}")
                    break
        except:
            pass
        print()
    else:
        print("❌ Failed")
        break

final_count = get_obs_count()
print(f"\nFinal observation_cycle_count: {final_count}")
print(f"Total increment: +{final_count - start_count}")

# Check gen7 log
try:
    with open(state_file, encoding='utf-8') as f:
        ls = json.load(f)
    gen7_log = ls.get("gen7_evolution_log", [])
    print(f"\nGen-7 Evolutions: {len(gen7_log)}")
    for entry in gen7_log:
        print(f"  Gen {entry['generation']}: {entry['laws_before']} → {entry['laws_after']} laws")
except Exception as e:
    print(f"Error reading gen7_log: {e}")
