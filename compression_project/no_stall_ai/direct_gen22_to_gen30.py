#!/usr/bin/env python3
"""Direct Gen-22 to Gen-30 Evolution via Gen7LawEvolver"""

import json
import sys
from pathlib import Path

# Setup paths
STATE_DIR = Path("nostall_os/state")
EVO_FILE = STATE_DIR / "law_evolution_history.json"
LAW_FILE = STATE_DIR / "law_pool.json"
TRACKER_FILE = STATE_DIR / "law_application_tracker.json"

def run_generations(start_gen, end_gen):
    """Execute generations directly via Gen7LawEvolver"""
    from gen7_law_evolver import Gen7LawEvolver
    
    print(f"[Loading] Gen-7 Law Evolver...")
    # Create evolver with required file paths
    evolver = Gen7LawEvolver(
        law_file=str(STATE_DIR / "law_pool.json"),
        tracker_file=str(TRACKER_FILE)
    )
    
    # Load current evolution history
    with open(EVO_FILE, 'r', encoding='utf-8') as f:
        evo_data = json.load(f)
    
    for target_gen in range(start_gen, end_gen + 1):
        print(f"\n[Executing] Gen-{target_gen}...")
        
        try:
            # Execute evolution step (no arguments needed)
            result = evolver.evolve_generation()
            
            if result:
                print(f"[SUCCESS] Gen-{target_gen}")
                print(f"  Population: {result.get('laws_after', 'N/A')}")
                print(f"  Mutations: {result.get('mutations_created', 'N/A')}")
                print(f"  Retired: {result.get('retired', 'N/A')}")
            else:
                print(f"[ERROR] Gen-{target_gen} evolution returned None")
                break
                
        except Exception as e:
            print(f"[ERROR] Gen-{target_gen}: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            break
    
    # Show final status
    with open(EVO_FILE, 'r', encoding='utf-8') as f:
        final_evo = json.load(f)
    
    final_gen = final_evo['generation_timeline'][-1]
    print(f"\n[Final Status]")
    print(f"  Generation: {final_gen['generation']}")
    print(f"  Population: {final_gen['laws_after']}")
    print(f"  Mutations: {final_gen['mutations_created']}")
    print(f"  Retired: {final_gen['retired']}")

if __name__ == '__main__':
    # Load current generation
    with open(EVO_FILE, 'r', encoding='utf-8') as f:
        evo = json.load(f)
    
    current_gen = evo['generation_timeline'][-1]['generation']
    start = current_gen + 1
    end = 30
    
    if start > end:
        print(f"[INFO] Already at Gen-{current_gen}, target is Gen-{end}")
        sys.exit(0)
    
    print(f"[Evolution] Gen-{start} to Gen-{end}")
    run_generations(start, end)
