#!/usr/bin/env python3
"""
Execute Gen-18 through Gen-20 to verify long-term population stability.
"""

import json
from pathlib import Path
from gen7_law_evolver import Gen7LawEvolver

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"

def run_multi_generation(num_gens: int = 3):
    """Execute multiple generations sequentially."""
    
    print("=" * 100)
    print(f"LONG-TERM STABILITY TEST: Gen-18 through Gen-{17 + num_gens}")
    print("=" * 100)
    
    law_file = STATE_DIR / "law.json"
    tracker_file = STATE_DIR / "law_application_tracker.json"
    
    for i in range(num_gens):
        try:
            evolver = Gen7LawEvolver(
                law_file=str(law_file),
                tracker_file=str(tracker_file),
                output_dir=str(STATE_DIR)
            )
            
            current_gen = evolver.current_generation
            print(f"\n[Generation {current_gen}]")
            
            result = evolver.evolve_generation()
            
            gen_num = result.get("generation")
            laws_before = result.get("laws_before")
            laws_after = result.get("laws_after")
            mutations = result.get("mutations_created")
            retired = result.get("retired")
            
            pop_ctrl = result.get("statistics", {}).get("population_control", {})
            cap_factor = pop_ctrl.get("cap_factor", "N/A")
            
            print(f"  Population: {laws_before} → {laws_after} ({laws_after - laws_before:+d})")
            print(f"  Mutations: {mutations}, Retired: {retired}")
            print(f"  Cap Factor: {cap_factor}")
            
            if retired > 0:
                print(f"  ✓ Darwin selection active")
        
        except Exception as e:
            print(f"  ✗ Error: {e}")
            import traceback
            traceback.print_exc()
            break
    
    print("\n" + "=" * 100)
    print("STABILITY TEST COMPLETE - Review with monitor_population_curve.py")
    print("=" * 100)

if __name__ == "__main__":
    run_multi_generation(num_gens=3)
