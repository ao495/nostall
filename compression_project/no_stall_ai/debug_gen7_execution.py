#!/usr/bin/env python
"""Debug Gen-7 execution"""
import json
from pathlib import Path
from nostall_parallel_runner import run_parallel_phase

state_file = Path("nostall_os/state/learning_state.json")

# Load before
with open(state_file, encoding='utf-8') as f:
    before = json.load(f)

before_count = before.get("observation_cycle_count", 0)
print(f"[Before] observation_cycle_count: {before_count}")

# Run one cycle
prompt = "テスト：このシステムの責務は何か？"
print(f"\n[Running] prompt: {prompt[:50]}...")
result = run_parallel_phase(prompt)
print(f"[Result] {result[:100]}...")

# Load after
with open(state_file, encoding='utf-8') as f:
    after = json.load(f)

after_count = after.get("observation_cycle_count", 0)
print(f"\n[After] observation_cycle_count: {after_count}")
print(f"[Change] {before_count} → {after_count} (delta: {after_count - before_count})")

# Check gen7_evolution_log
gen7_log = after.get("gen7_evolution_log", [])
if gen7_log:
    print(f"\n[Gen-7] Evolutions recorded: {len(gen7_log)}")
    print(f"[Gen-7] Latest: {json.dumps(gen7_log[-1], ensure_ascii=False, indent=2)}")
else:
    print("\n[Gen-7] No evolution log entries")

# Check if Gen-7 WOULD fire next
next_count = after_count + 1
if next_count % 10 == 0:
    print(f"\n⚠️  GEN-7 WILL FIRE ON NEXT CYCLE ({next_count})!")
else:
    cycles_left = 10 - (after_count % 10)
    print(f"\n[Info] {cycles_left} cycles remaining until Gen-2 fires")
