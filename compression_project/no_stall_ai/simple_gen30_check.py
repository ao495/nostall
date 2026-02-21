#!/usr/bin/env python3
"""Simple Gen-30 Evolution Runner"""

import json
import sys
from pathlib import Path

STATE_DIR = Path("nostall_os/state")
EVO_FILE = STATE_DIR / "law_evolution_history.json"

def main():
    print("[Gen-30 Evolution] Starting...")
    
    # Load current state
    with open(EVO_FILE, 'r', encoding='utf-8') as f:
        evo = json.load(f)
    
    timeline = evo['generation_timeline']
    current_gen = timeline[-1]['generation']
    
    print(f"[Current] Gen-{current_gen}")
    print(f"[Target] Gen-30")
    print(f"[Remaining] {30 - current_gen} generations")
    
    # Check Soft Cap
    print("\n[Soft Cap Check]")
    print(f"  POPULATION_CAP: 1800 (from nostall_parallel_runner.py)")
    print(f"  MIN_MUTATION_RATE: 0.15")
    
    # Show recent metrics
    print("\n[Recent Generations]")
    for gen_entry in timeline[-5:]:
        g = gen_entry['generation']
        p = gen_entry['laws_after']
        m = gen_entry['mutations_created']
        r = gen_entry['retired']
        conf = gen_entry.get('avg_confidence_after', 0)
        print(f"  Gen-{g}: pop={p}, mut={m}, ret={r}, conf={conf:.4f}")
    
    if current_gen >= 30:
        print("\n[COMPLETE] Already at or past Gen-30")
        return
    
    print("\n[Next Step] Run loop_engine.py or nostall_local_engine.py to continue evolution")

if __name__ == '__main__':
    main()
