#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Judgment: Should we continue running cycles?

Criteria:
1. flow_delta < 0.15 → Continue
2. application_log entries > 0 with delta ~0.1 → Good progress
3. policy parallel_depth / mutation_rate plateau → Stop
"""

import json
from pathlib import Path

learning_state_file = Path('nostall_os/state/learning_state.json')
tracker_file = Path('nostall_os/state/law_application_tracker.json')
ace_policy_file = Path('nostall_os/state/ace_policy_log.json')

print('=' * 70)
print('CYCLE CONTINUATION JUDGMENT')
print('=' * 70)

# Load learning state
ls = json.load(open(learning_state_file, 'r', encoding='utf-8'))

# Criterion 1: flow_delta
flow_delta_history = ls.get('flow_delta_history', [])
latest_delta = flow_delta_history[-1] if flow_delta_history else 0
print('\n[CRITERION 1: flow_delta]')
print('  Latest flow_delta: %.4f' % latest_delta)
if latest_delta < 0.15:
    print('  ✓ < 0.15 → Continue cycles')
else:
    print('  ✗ >= 0.15 → Consider stopping')

# Criterion 2: application_log and delta
tracker = json.load(open(tracker_file, 'r', encoding='utf-8'))
app_log = tracker.get('application_log', [])
print('\n[CRITERION 2: law application progress]')
print('  Total applications: %d' % len(app_log))
if app_log:
    recent_apps = app_log[-10:]
    recent_deltas = [a.get('delta_improvement', 0) for a in recent_apps]
    avg_recent_delta = sum(recent_deltas) / len(recent_deltas) if recent_deltas else 0
    print('  Recent 10 apps avg delta: %.4f' % avg_recent_delta)
    positive_apps = len([d for d in recent_deltas if d > 0.01])
    print('  Positive applications (delta > 0.01): %d / 10' % positive_apps)
    if positive_apps > 5:
        print('  ✓ Good progress → Continue')
    else:
        print('  ⚠ Plateau possible → Check policy')
else:
    print('  (no applications yet)')

# Criterion 3: ACE policy evolution
print('\n[CRITERION 3: ACE policy plateau]')
if ace_policy_file.exists():
    ace_log = json.load(open(ace_policy_file, 'r', encoding='utf-8'))
    policies = ace_log.get('policies', [])
    if policies:
        latest_policy = policies[-1]
        print('  Latest policy:')
        print('    parallel_depth: %d' % latest_policy.get('parallel_depth', 0))
        print('    mutation_rate: %.2f' % latest_policy.get('mutation_rate', 0))
        
        # Check trend (last 3 policies)
        if len(policies) >= 3:
            depths = [p.get('parallel_depth', 0) for p in policies[-3:]]
            rates = [p.get('mutation_rate', 0) for p in policies[-3:]]
            depth_trend = depths[-1] - depths[0]
            rate_trend = rates[-1] - rates[0]
            print('  Trends (last 3):')
            print('    depth change: %+d' % depth_trend)
            print('    rate change: %+.2f' % rate_trend)
            
            if abs(depth_trend) < 1 and abs(rate_trend) < 0.05:
                print('  ⚠ Policy plateau detected')
            else:
                print('  ✓ Policy still evolving')
else:
    print('  (ace_policy_log not found)')

# Final recommendation
print('\n' + '=' * 70)
print('[RECOMMENDATION]')
obs_count = ls.get('observation_cycle_count', 0)
if latest_delta < 0.15:
    remaining_target = 50 - obs_count
    if remaining_target > 10:
        print('Suggestion: Run 10 more cycles to accumulate data')
        print('Command: python run_cycles_41_50.py')
    else:
        print('Suggestion: Run remaining cycles: %d' % remaining_target)
else:
    print('Flow delta is high. Consider stopping and analyzing.')
print('=' * 70)
