#!/usr/bin/env python3
"""Run 1-3 observation cycles and extract adaptive payload."""

import json
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"
LEARNING_STATE_PATH = STATE_DIR / "learning_state.json"

def run_cycle(cycle_num):
    """Execute one parallel phase runner cycle."""
    from nostall_parallel_runner import run_parallel_phase
    
    print(f"\n[Cycle {cycle_num}] Starting...")
    prompt = f"Observation cycle #{cycle_num}"
    
    try:
        answer = run_parallel_phase(text=prompt, history=None)
        print(f"[Cycle {cycle_num}] Complete")
        return True
    except Exception as e:
        print(f"[Cycle {cycle_num}] ERROR: {e}")
        return False

def extract_adaptive_data():
    """Extract ultra_mini_history and mini_factory_history."""
    if not LEARNING_STATE_PATH.exists():
        print("[ERROR] learning_state.json not found")
        return None
    
    with open(LEARNING_STATE_PATH, 'r', encoding='utf-8') as f:
        ls = json.load(f)
    
    result = {
        'ultra_mini_history': ls.get('ultra_mini_history', []),
        'mini_factory_history': ls.get('mini_factory_history', []),
        'observation_cycle_count': ls.get('observation_cycle_count', 0),
    }
    
    return result

def main():
    print("[Adaptive Mini Runner] Starting 1-3 cycle extraction...\n")
    
    # Get initial cycle count
    with open(LEARNING_STATE_PATH, 'r', encoding='utf-8') as f:
        ls_initial = json.load(f)
    
    start_cycle = ls_initial.get('observation_cycle_count', 0) + 1
    target_cycles = 3
    
    print(f"[Start Cycle] {start_cycle}")
    print(f"[Target Cycles] 3")
    print(f"[Goal] Extract ultra_mini_history and mini_factory_history\n")
    
    # Run cycles
    for i in range(target_cycles):
        cycle_num = start_cycle + i
        success = run_cycle(cycle_num)
        if not success:
            print(f"[Warning] Cycle {cycle_num} failed, continuing...")
        time.sleep(5)  # Brief pause between cycles
    
    # Extract and display data
    print("\n" + "="*80)
    print("[ADAPTIVE PAYLOAD EXTRACTION]")
    print("="*80 + "\n")
    
    data = extract_adaptive_data()
    if not data:
        print("[ERROR] Could not extract data")
        return 1
    
    print(f"[observation_cycle_count] {data['observation_cycle_count']}\n")
    
    # Print ultra_mini_history
    print("[ultra_mini_history]")
    if data['ultra_mini_history']:
        print(f"Entries: {len(data['ultra_mini_history'])}")
        for i, entry in enumerate(data['ultra_mini_history'][-3:], 1):
            print(f"\n  Entry {i}:")
            print(json.dumps(entry, indent=4, ensure_ascii=False))
    else:
        print("(empty)")
    
    # Print mini_factory_history
    print("\n[mini_factory_history]")
    if data['mini_factory_history']:
        print(f"Entries: {len(data['mini_factory_history'])}")
        for i, entry in enumerate(data['mini_factory_history'][-3:], 1):
            print(f"\n  Entry {i}:")
            print(json.dumps(entry, indent=4, ensure_ascii=False))
    else:
        print("(empty)")
    
    # Save to file for backup
    output_file = ROOT_DIR / "adaptive_payload_extraction.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"\n[Saved] {output_file}")
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
