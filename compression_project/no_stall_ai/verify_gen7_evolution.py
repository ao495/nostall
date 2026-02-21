#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Direct verification: Can we see Gen-7 evolution by just incrementing cycles?
"""

import json
from pathlib import Path
from gen7_law_evolver import Gen7LawEvolver

state_file = Path('nostall_os/state/learning_state.json')
law_file = Path('nostall_os/state/law.json')
tracker_file = Path('nostall_os/state/law_application_tracker.json')
evo_file = Path('nostall_os/state/law_evolution_history.json')

print('=' * 70)
print('GEN-7 DIRECT VERIFICATION')
print('=' * 70)

# Load current evo state
evo = json.load(open(evo_file, 'r', encoding='utf-8'))
latest_gen = evo['generation_timeline'][-1] if evo['generation_timeline'] else None

print(f'\n[CURRENT STATE]')
print(f'Latest generation: Gen-{latest_gen["generation"] if latest_gen else "?"}')
if latest_gen:
    print(f'  Laws: {latest_gen["laws_before"]} → {latest_gen["laws_after"]}')
    print(f'  Mutations: {latest_gen["mutations_created"]}')
    print(f'  Confidence updates: {latest_gen.get("confidence_delta", 0):.4f}')

# Try to evolve Gen-7
print(f'\n[EXECUTING GEN-7]')
evolver = Gen7LawEvolver(str(law_file), str(tracker_file))
print(f'Current generation: {evolver.current_generation}')

result = evolver.evolve_generation()
print(f'Evolution result: {result["success"]}')
print(f'  Laws: {result["laws_before"]} → {result["laws_after"]}')
print(f'  Mutations: {result["mutations_created"]}')
print(f'  Retirements: {result["retired"]}')
print(f'  Confidence updates: {result["confidence_updates"]}')

# Check new evo
evo_new = json.load(open(evo_file, 'r', encoding='utf-8'))
new_gen = evo_new['generation_timeline'][-1]

print(f'\n[NEW GENERATION]')
print(f'Gen-{new_gen["generation"]} at {new_gen["timestamp"]}')
print(f'  Laws: {new_gen["laws_before"]} → {new_gen["laws_after"]}')
print(f'  Confidence delta: {new_gen["confidence_delta"]:.4f}')
print(f'  High performers: {new_gen["high_performers"]}')

print('\n' + '=' * 70)
