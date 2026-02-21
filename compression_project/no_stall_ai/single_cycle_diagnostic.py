#!/usr/bin/env python3
"""Check system status and run a single parallel phase cycle."""

import json
import sys
from pathlib import Path
import time

STATE_DIR = Path("nostall_os/state")
LEARNING_STATE_PATH = STATE_DIR / "learning_state.json"
EVO_FILE = STATE_DIR / "law_evolution_history.json"

def check_status():
    """Print current system status."""
    print("=" * 80)
    print("[SYSTEM STATUS CHECK]")
    print("=" * 80)
    
    with open(LEARNING_STATE_PATH, 'r', encoding='utf-8') as f:
        ls = json.load(f)
    
    with open(EVO_FILE, 'r', encoding='utf-8') as f:
        evo = json.load(f)
    
    latest_gen = evo['generation_timeline'][-1]
    
    print(f"\n[Law Evolution]")
    print(f"  Current Generation: {latest_gen['generation']}")
    print(f"  Population: {latest_gen['laws_after']}")
    print(f"  Avg Confidence: {latest_gen.get('avg_confidence_after', 'N/A')}")
    
    print(f"\n[Observation Cycles]")
    print(f"  observation_cycle_count: {ls.get('observation_cycle_count', 0)}")
    print(f"  mini_registry entries: {len(ls.get('mini_registry', {}))}")
    
    print(f"\n[Adaptive Mini Output]")
    ultra_hist = ls.get('ultra_mini_history', [])
    factory_hist = ls.get('mini_factory_history', [])
    print(f"  ultra_mini_history: {len(ultra_hist)} entries")
    print(f"  mini_factory_history: {len(factory_hist)} entries")
    
    print("\n" + "=" * 80)

def run_single_cycle():
    """Run one parallel phase cycle."""
    print("\n[Starting Single Parallel Phase Cycle]")
    print("-" * 80)
    
    from nostall_parallel_runner import run_parallel_phase
    
    # Get current cycle number
    with open(LEARNING_STATE_PATH, 'r', encoding='utf-8') as f:
        ls_before = json.load(f)
    
    cycle_num = ls_before.get('observation_cycle_count', 0) + 1
    
    try:
        print(f"[Cycle #{cycle_num}] Running run_parallel_phase...")
        answer = run_parallel_phase(text=f"Observation cycle #{cycle_num}", history=None)
        print(f"[Cycle #{cycle_num}] Completed")
        
        # Reload and check
        time.sleep(2)
        with open(LEARNING_STATE_PATH, 'r', encoding='utf-8') as f:
            ls_after = json.load(f)
        
        cycle_after = ls_after.get('observation_cycle_count', 0)
        ultra_after = len(ls_after.get('ultra_mini_history', []))
        factory_after = len(ls_after.get('mini_factory_history', []))
        
        print(f"\n[Results]")
        print(f"  observation_cycle_count: {cycle_after}")
        print(f"  ultra_mini_history entries: {ultra_after}")
        print(f"  mini_factory_history entries: {factory_after}")
        
        return True
    except Exception as e:
        print(f"[ERROR] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    check_status()
    success = run_single_cycle()
    
    print("\n" + "=" * 80)
    check_status()
    
    return 0 if success else 1

if __name__ == '__main__':
    sys.exit(main())
