#!/usr/bin/env python
"""
Simple driver: Run cycles until Gen-7 Gen-2 fires
"""
import json
from pathlib import Path
import subprocess
import sys
import time

state_file = Path("nostall_os/state/learning_state.json")

def get_status():
    """Get observation count and gen7 log"""
    try:
        with open(state_file, encoding='utf-8') as f:
            ls = json.load(f)
        obs_count = ls.get("observation_cycle_count", 0)
        gen7_log = ls.get("gen7_evolution_log", [])
        return obs_count, gen7_log
    except Exception as e:
        print(f"Error reading state: {e}")
        return 0, []

obs_count, gen7_log = get_status()
print(f"[Start] observation_cycle_count={obs_count}, gen7_entries={len(gen7_log)}")
print()

# Run until Gen-2 fires
max_iterations = 20
for iteration in range(max_iterations):
    print(f"[Iteration {iteration+1}/{max_iterations}] Running run_observation_cycle.py...", end="", flush=True)
    
    try:
        result = subprocess.run(
            [sys.executable, "run_observation_cycle.py"],
            capture_output=True,
            timeout=600  # 10 minutes
        )
        print(" ✅", end="")
    except subprocess.TimeoutExpired:
        print(" ⏱️ TIMEOUT")
        break
    except Exception as e:
        print(f" ❌ Error: {e}")
        break
    
    # Check status
    obs_count, gen7_log = get_status()
    print(f" (obs_count={obs_count}, gen7={len(gen7_log)} entries)")
    
    # Check if Gen-2 fired
    if len(gen7_log) > 1:
        latest = gen7_log[-1]
        if latest.get("generation") == 2:
            print()
            print("🎉🎉🎉 GEN-7 GENERATION 2 FIRED! 🎉🎉🎉")
            print(f"Laws: {latest['laws_before']} → {latest['laws_after']} (+{latest['laws_after']-latest['laws_before']})")
            print(f"Mutations: {latest['mutations_created']}")
            print(f"Retirements: {latest['retired']}")
            print(f"Confidence change: {latest.get('confidence_delta', 'N/A')}")
            break
    
    # Safety check: break if observation_count exceeds 50
    if obs_count > 50:
        print("\n⚠️  observation_cycle_count exceeded 50, stopping")
        break

print(f"\n[Final] observation_cycle_count={obs_count}, gen7_entries={len(gen7_log)}")
if gen7_log:
    for i, entry in enumerate(gen7_log):
        print(f"  Gen-{entry['generation']}: {entry['laws_before']} → {entry['laws_after']} laws")
