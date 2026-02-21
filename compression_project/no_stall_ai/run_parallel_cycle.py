#!/usr/bin/env python3
"""Run a single observation cycle with nostall_parallel_runner."""

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR))

from nostall_parallel_runner import run_parallel_phase

STATE_DIR = ROOT_DIR / "nostall_os" / "state"
LEARNING_STATE_PATH = STATE_DIR / "learning_state.json"

def main():
    """Execute one observation cycle."""
    print("[Cycle Runner] Starting observation cycle...")
    
    # Load current learning state
    if not LEARNING_STATE_PATH.exists():
        print(f"[ERROR] {LEARNING_STATE_PATH} not found")
        sys.exit(1)
    
    with open(LEARNING_STATE_PATH, 'r', encoding='utf-8') as f:
        learning_state = json.load(f)
    
    cycle_num = learning_state.get('observation_cycle_count', 0) + 1
    print(f"[Cycle] #{cycle_num}")
    
    try:
        # Run one cycle of parallel phase runner
        prompt = f"Observation cycle #{cycle_num}"
        answer = run_parallel_phase(text=prompt, history=None)
        if answer is None:
            print("\n[Result] No answer returned (runner raised an error).")
        else:
            print(f"\n[Result] {answer[:200]}...")
        
        # Reload learning state (it's updated by run_parallel_phase)
        with open(LEARNING_STATE_PATH, 'r', encoding='utf-8') as f:
            learning_state = json.load(f)
        
        print(f"\n[observation_cycle_count] {learning_state.get('observation_cycle_count', 0)}")
        
        # Print ultra_mini_history
        ultra_hist = learning_state.get('ultra_mini_history', [])
        if ultra_hist:
            print(f"\n[ultra_mini_history] {len(ultra_hist)} entries")
            latest_ultra = ultra_hist[-1]
            print("Latest entry:")
            print(json.dumps(latest_ultra, indent=2, ensure_ascii=False))
        else:
            print("[ultra_mini_history] Empty")
        
        # Print mini_factory_history
        factory_hist = learning_state.get('mini_factory_history', [])
        if factory_hist:
            print(f"\n[mini_factory_history] {len(factory_hist)} entries")
            latest_factory = factory_hist[-1]
            print("Latest entry:")
            print(json.dumps(latest_factory, indent=2, ensure_ascii=False))
        else:
            print("[mini_factory_history] Empty")
        
    except Exception as e:
        print(f"[ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == '__main__':
    main()
