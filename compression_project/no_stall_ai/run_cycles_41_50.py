#!/usr/bin/env python
"""
Run Cycles 41-50 to accumulate success_rate data for Gen-4
After this, Gen-4 will fire at observation_cycle_count=40 and we'll see:
- Confidence updates (Bayesian selection)
- First law retirements
- Population fitness-based restructuring
"""
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

state_file = Path("nostall_os/state/learning_state.json")

def get_status():
    """Get current evolution status"""
    try:
        with open(state_file, encoding='utf-8') as f:
            ls = json.load(f)
        obs_count = ls.get("observation_cycle_count", 0)
        gen7_log = ls.get("gen7_evolution_log", [])
        return obs_count, gen7_log
    except:
        return 0, []

# Start message
obs_count, gen7_log = get_status()
print("[CYCLES 41-50 EXECUTION]")
print(f"Starting observation_cycle_count: {obs_count}")
print(f"Current generations: {len(gen7_log)}")
print()
print("Goal: Accumulate success_rate data in law_application_tracker.json")
print("After 10 cycles, Gen-4 will fire at observation_cycle_count=40")
print("=" * 60)
print()

# Run 10 cycles in parallel
max_iterations = 10
timeout_per_cycle = 1200
parallel_workers = min(2, max_iterations)
results = []

def run_cycle(iteration: int):
    try:
        completed = subprocess.run(
            [sys.executable, "run_observation_cycle.py"],
            capture_output=True,
            timeout=timeout_per_cycle,
        )
        return iteration, completed.returncode, completed.stdout.decode(errors="ignore"), "OK" if completed.returncode == 0 else f"ERROR({completed.returncode})"
    except subprocess.TimeoutExpired:
        return iteration, None, "", "TIMEOUT"
    except Exception as exc:
        return iteration, None, "", f"ERROR({exc})"

print(f"Scheduling {max_iterations} cycles with {parallel_workers} workers...")
with ThreadPoolExecutor(max_workers=parallel_workers) as executor:
    future_to_iter = {executor.submit(run_cycle, i): i for i in range(1, max_iterations + 1)}
    for future in as_completed(future_to_iter):
        iteration = future_to_iter[future]
        obs_count, gen7_log = get_status()
        status_line = f"[Cycle 41+{iteration-1}] obs_count={obs_count}"
        try:
            iter_id, returncode, stdout, label = future.result()
            print(f"{status_line} → {label}")
            if stdout.strip():
                print(f"    Output sample: {stdout.strip().splitlines()[0][:100]}")
        except Exception as exc:
            print(f"{status_line} → EXCEPTION: {exc}")
        results.append(iteration)
        if len(gen7_log) > 3:
            latest = gen7_log[-1]
            if latest.get("generation") == 4:
                print()
                print("=" * 60)
                print("🎉🎉🎉 GEN-4 FIRED! 🎉🎉🎉")
                print("=" * 60)
                print(f"Laws: {latest['laws_before']} → {latest['laws_after']} ({latest['laws_after']-latest['laws_before']:+d})")
                print(f"Mutations: {latest['mutations_created']}")
                print(f"Retirements: {latest['retired']} ⭐ (FIRST RETIREMENTS EXPECTED HERE!)")
                print(f"Confidence shift: {latest.get('confidence_delta', 0):.4f}")
                break

print()
print(f"Final observation_cycle_count: {obs_count}")
if gen7_log:
    print(f"Total generations: {len(gen7_log)}")
    for entry in gen7_log[-3:]:
        print(f"  Gen-{entry['generation']}: {entry['laws_before']}→{entry['laws_after']} laws ({entry['mutations_created']} mutations, {entry['retired']} retired)")
