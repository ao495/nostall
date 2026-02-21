#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Prepare to run 30 more cycles and monitor evolution
Cycles 13-42, with Gen-7 check every 5 cycles
"""

import json
from pathlib import Path
from gen7_law_evolver import Gen7LawEvolver
import time

state_file = Path('nostall_os/state/learning_state.json')
law_file = Path('nostall_os/state/law.json')
tracker_file = Path('nostall_os/state/law_application_tracker.json')
evo_file = Path('nostall_os/state/law_evolution_history.json')

print('=' * 70)
print('RUNNING 30 CYCLES (13-42) WITH GEN-7 MONITORING')
print('=' * 70)

# Increment 30 times
for cycle in range(30):
    # Load and update
    ls = json.load(open(state_file, 'r', encoding='utf-8'))
    obs_before = ls.get('observation_cycle_count', 0)
    ls['observation_cycle_count'] = obs_before + 1
    
    with open(state_file, 'w', encoding='utf-8') as f:
        json.dump(ls, f, indent=2, ensure_ascii=False)
    
    obs_after = ls.get('observation_cycle_count', 0)
    
    # Every 5 cycles, run Gen-7
    if (cycle + 1) % 5 == 0:
        evolver = Gen7LawEvolver(str(law_file), str(tracker_file))
        result = evolver.evolve_generation()
        
        evo = json.load(open(evo_file, 'r', encoding='utf-8'))
        latest_gen = evo['generation_timeline'][-1]
        
        print(f'\n[Cycle {obs_after:3d}] Gen-{latest_gen["generation"]}:')
        print(f'  Population: {result["laws_before"]:4d} → {result["laws_after"]:4d} (+{result["mutations_created"]:3d} mut)')
        print(f'  Retirements: {result["retired"]}')
        print(f'  Confidence updates: {result["confidence_updates"]}')
        print(f'  Avg shift: {result["avg_confidence_shift"]:+.4f}')
    else:
        print(f'[Cycle {obs_after:3d}]', end=' ', flush=True)
        if (cycle + 1) % 10 == 0:
            print()

print('\n' + '=' * 70)
print('EXECUTION COMPLETE')

# Final summary
evo = json.load(open(evo_file, 'r', encoding='utf-8'))
latest_gen = evo['generation_timeline'][-1]
ls = json.load(open(state_file, 'r', encoding='utf-8'))

print(f'\nFinal observation_cycle_count: {ls.get("observation_cycle_count", 0)}')
print(f'Final law population: {latest_gen["laws_after"]}')
print(f'Total generations: {len(evo["generation_timeline"])}')

print('=' * 70)
