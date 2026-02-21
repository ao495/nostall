#!/usr/bin/env python3
"""Test Gen-7 directly and check if failure counts are used."""

from pathlib import Path
from gen7_law_evolver import Gen7LawEvolver

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"

law_file = STATE_DIR / "law.json"
tracker_file = STATE_DIR / "law_application_tracker.json"

print("[LOADING GEN-7 EVOLVER]")
evolver = Gen7LawEvolver(
    law_file=str(law_file),
    tracker_file=str(tracker_file),
    output_dir=str(STATE_DIR)
)

print(f"Laws loaded: {len(evolver.laws)}")

# Check applied laws
applied = [l for l in evolver.laws if l.get('success_count', 0) + l.get('failure_count', 0) > 0]
print(f"Laws with attempt data: {len(applied)}")

# Check conditions
condition1 = 0
condition2 = 0
condition3 = 0

for law in applied:
    confidence = law.get('confidence', 0.5)
    success_count = law.get('success_count', 0)
    failure_count = law.get('failure_count', 0)
    recent_success = law.get('recent_success_cycles', [])
    
    if confidence < 0.45:
        condition1 += 1
    
    if len(recent_success) >= 3:
        if sum(recent_success[-3:]) == 0:
            condition2 += 1
    
    if failure_count > 0 and success_count < (failure_count * 0.5):
        condition3 += 1

print(f"\nRETIREMENT CONDITIONS IN EVOLVER:")
print(f"  Condition 1 (conf < 0.45): {condition1}")
print(f"  Condition 2 (recent 3 = 0): {condition2}")
print(f"  Condition 3 (success < fail*0.5): {condition3}")
print(f"  TOTAL TO RETIRE: {condition1 + condition2 + condition3}")

# Show sample
if applied:
    sample = applied[0]
    print(f"\nSample applied law:")
    print(f"  confidence: {sample.get('confidence', 0.5):.3f}")
    print(f"  success_count: {sample.get('success_count', 0)}")
    print(f"  failure_count: {sample.get('failure_count', 0)}")

# Show sample with failures
has_failures = [l for l in applied if l.get('failure_count', 0) > 0]
if has_failures:
    sample = has_failures[0]
    print(f"\nSample with failures:")
    print(f"  law_id: {sample.get('law_id')}")
    print(f"  confidence: {sample.get('confidence', 0.5):.3f}")
    print(f"  success_count: {sample.get('success_count', 0)}")
    print(f"  failure_count: {sample.get('failure_count', 0)}")
