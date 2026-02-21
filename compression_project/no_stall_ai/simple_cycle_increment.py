#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Simple sequential cycle runner: just increment observation_cycle_count manually
and let Gen-7 handle the evolution
"""

import json
from pathlib import Path
import time

state_file = Path('nostall_os/state/learning_state.json')

print('=' * 70)
print('SIMPLE SEQUENTIAL CYCLES')
print('=' * 70)

for i in range(10):
    # Load current state
    ls = json.load(open(state_file, 'r', encoding='utf-8'))
    obs_before = ls.get('observation_cycle_count', 0)
    
    # Increment
    ls['observation_cycle_count'] = obs_before + 1
    
    # Persist
    with open(state_file, 'w', encoding='utf-8') as f:
        json.dump(ls, f, indent=2, ensure_ascii=False)
    
    obs_after = ls.get('observation_cycle_count', 0)
    print(f'[Cycle {i+1:2d}] observation_cycle_count: {obs_before} → {obs_after}')
    
    time.sleep(1)  # Small delay to avoid collision

print('=' * 70)
print('Done. observation_cycle_count incremented by 10')
