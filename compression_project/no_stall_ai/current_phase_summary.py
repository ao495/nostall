#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Current phase summary: After Gen-7 Gen-6 execution
"""

import json
from pathlib import Path

evo_file = Path('nostall_os/state/law_evolution_history.json')
tracker_file = Path('nostall_os/state/law_application_tracker.json')
state_file = Path('nostall_os/state/learning_state.json')

evo = json.load(open(evo_file, 'r', encoding='utf-8'))
tracker = json.load(open(tracker_file, 'r', encoding='utf-8'))
state = json.load(open(state_file, 'r', encoding='utf-8'))

print('=' * 70)
print('CURRENT EVOLUTION PHASE SUMMARY')
print('=' * 70)

print('\n[POPULATION DYNAMICS]')
gens = evo['generation_timeline']
for i, gen in enumerate(gens[-5:]):  # Last 5
    g = gen['generation']
    before = gen['laws_before']
    after = gen['laws_after']
    muts = gen['mutations_created']
    ret = gen['retired']
    print(f'  Gen-{g}: {before:3d} → {after:3d} (+{muts:3d} mut, -{ret} ret)')

print(f'\nTotal law population: {gens[-1]["laws_after"]}')
print(f'Total generations: {len(gens)}')

print('\n[CONFIDENCE EVOLUTION]')
print('Confidence updates (last 3 gens):')
for gen in gens[-3:]:
    g = gen['generation']
    delta = gen['confidence_delta']
    print(f'  Gen-{g}: delta = {delta:+.4f}')

print('\n[LAW APPLICATION TRACKER]')
apps = tracker.get('application_log', [])
print(f'Total applications: {len(apps)}')
sr_count = len(tracker.get('success_rates', {}))
print(f'Laws with success_rate data: {sr_count}')
if apps:
    recent = apps[-5:]
    print(f'Recent 5 applications:')
    for i, app in enumerate(recent):
        print(f'  App {len(apps)-5+i}: delta={app.get("delta_improvement", 0):.4f}, success={app.get("success", False)}')

print('\n[NEXT ACTIONS]')
obs_count = state.get('observation_cycle_count', 0)
print(f'Current observation_cycle_count: {obs_count}')
print(f'Remaining until Gen-8 trigger (100): {100 - obs_count}')

print('\n' + '=' * 70)
print('[JUDGMENT]')
print('Population is growing exponentially (416 → 638 in Gen-7)')
print('Confidence updates are active (394 laws updated)')
print('Next: Continue cycles to observe convergence / plateau')
print('=' * 70)
