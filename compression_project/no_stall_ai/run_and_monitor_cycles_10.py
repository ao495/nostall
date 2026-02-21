#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Run 10 more cycles (51-60) and monitor ACE policy evolution
"""

import subprocess
import sys
import json
import time
from pathlib import Path

print('=' * 70)
print('EXECUTING CYCLES 51-60 WITH MONITORING')
print('=' * 70)

learning_state_file = Path('nostall_os/state/learning_state.json')
tracker_file = Path('nostall_os/state/law_application_tracker.json')

# Check starting state
ls_before = json.load(open(learning_state_file, 'r', encoding='utf-8'))
obs_before = ls_before.get('observation_cycle_count', 0)
tracker_before = json.load(open(tracker_file, 'r', encoding='utf-8'))
apps_before = len(tracker_before.get('application_log', []))

print(f'\n[BEFORE] obs_count: {obs_before}, applications: {apps_before}')

# Run cycles
print('\n[EXECUTING] run_cycles_41_50.py (will run 10 more cycles)')
try:
    result = subprocess.run(
        [sys.executable, 'run_cycles_41_50.py'],
        timeout=600,  # 10 min timeout
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        print('[ERROR] Cycles failed')
        print(result.stderr[-500:] if result.stderr else result.stdout[-500:])
except subprocess.TimeoutExpired:
    print('[TIMEOUT] Cycles took > 10 min')

time.sleep(2)

# Check final state
ls_after = json.load(open(learning_state_file, 'r', encoding='utf-8'))
obs_after = ls_after.get('observation_cycle_count', 0)
tracker_after = json.load(open(tracker_file, 'r', encoding='utf-8'))
apps_after = len(tracker_after.get('application_log', []))

print(f'\n[AFTER] obs_count: {obs_after}, applications: {apps_after}')
print(f'Progress: +{obs_after - obs_before} cycles, +{apps_after - apps_before} applications')

# Analyze improvement
flow_deltas = ls_after.get('flow_delta_history', [])
if len(flow_deltas) >= 2:
    delta_before = flow_deltas[-11] if len(flow_deltas) > 10 else flow_deltas[0]
    delta_after = flow_deltas[-1]
    print(f'\nFlow delta: {delta_before:.4f} → {delta_after:.4f}')

# Show recent applications
print('\n[RECENT APPLICATIONS]')
recent_apps = tracker_after.get('application_log', [])[-5:]
for i, app in enumerate(recent_apps):
    print(f'  App {len(tracker_after.get("application_log", [])) - 5 + i}: delta_improvement={app.get("delta_improvement", 0):.4f}')

print('\n' + '=' * 70)
