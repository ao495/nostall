#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Verification script: Check if placeholder applications are being recorded

Goal:
1. Run observation_cycle once
2. Check if law_application_tracker is populated with data
3. Verify success_rates > 0 for at least some laws
4. Then Gen-7 can proceed with confidence updates
"""

import json
import subprocess
import sys
import time
from pathlib import Path

print('=' * 70)
print('GEN-6 PLACEHOLDER APPLICATION VERIFICATION')
print('=' * 70)

tracker_file = Path('nostall_os/state/law_application_tracker.json')
law_file = Path('nostall_os/state/law.json')

# BEFORE state
print('\n[BEFORE - Current state]')
if tracker_file.exists():
    tracker_before = json.load(open(tracker_file, 'r', encoding='utf-8'))
    sr_before = len(tracker_before.get('success_rates', {}))
    tc_before = len(tracker_before.get('total_counts', {}))
    app_before = len(tracker_before.get('application_log', []))
    print('  success_rates entries: %d' % sr_before)
    print('  total_counts entries: %d' % tc_before)
    print('  application_log entries: %d' % app_before)
else:
    print('  Tracker file not found')
    sr_before = 0
    tc_before = 0
    app_before = 0

if law_file.exists():
    laws_data = json.load(open(law_file, 'r', encoding='utf-8'))
    law_count = len(laws_data.get('discovered_laws', []))
    print('  Laws in law.json: %d' % law_count)
else:
    law_count = 0

# RUN one observation cycle
print('\n[EXECUTING] python run_observation_cycle.py')
print('  This will apply Gen-6 to laws and record placeholder applications...')
print('')

try:
    result = subprocess.run(
        [sys.executable, 'run_observation_cycle.py'],
        timeout=300,
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        print('[ERROR] Cycle failed:')
        print(result.stderr[-500:] if result.stderr else result.stdout[-500:])
        sys.exit(1)
except subprocess.TimeoutExpired:
    print('[ERROR] Cycle timed out')
    sys.exit(1)

time.sleep(2)

# AFTER state
print('\n[AFTER - Updated state]')
if tracker_file.exists():
    tracker_after = json.load(open(tracker_file, 'r', encoding='utf-8'))
    sr_after = len(tracker_after.get('success_rates', {}))
    tc_after = len(tracker_after.get('total_counts', {}))
    app_after = len(tracker_after.get('application_log', []))
    print('  success_rates entries: %d (was %d, +%d)' % (sr_after, sr_before, sr_after - sr_before))
    print('  total_counts entries: %d (was %d, +%d)' % (tc_after, tc_before, tc_after - tc_before))
    print('  application_log entries: %d (was %d, +%d)' % (app_after, app_before, app_after - app_before))
    
    # Check success_rate values
    sr_values = list(tracker_after.get('success_rates', {}).values())
    if sr_values:
        print('\n[SUCCESS_RATE VALUES]')
        positive_rates = [v for v in sr_values if v > 0]
        zero_rates = [v for v in sr_values if v == 0]
        print('  Positive success_rates: %d / %d' % (len(positive_rates), len(sr_values)))
        print('  Zero success_rates: %d / %d' % (len(zero_rates), len(sr_values)))
        if positive_rates:
            print('  Sample values: %s' % str(positive_rates[:5]))
else:
    print('  Tracker file still not found!')
    sr_after = 0
    tc_after = 0
    app_after = 0

# Verdict
print('\n[VERDICT]')
if sr_after > 0 and sr_after > sr_before:
    print('  SUCCESS! Placeholder applications are being recorded.')
    print('  Gen-7 should now have success_rate > 0 data for confidence updates.')
    
    # Check if any success_rates are > 0
    tracker = json.load(open(tracker_file, 'r', encoding='utf-8'))
    sr_positive = [k for k, v in tracker.get('success_rates', {}).items() if v > 0]
    if sr_positive:
        print('  Sample laws with success_rate > 0:')
        for law_id in sr_positive[:3]:
            print('    - %s: %f' % (law_id, tracker['success_rates'][law_id]))
    
    print('\n  Next step: Run Gen-7 evolution and check for confidence_updates!')
else:
    print('  FAILURE: Placeholder applications not being recorded.')
    print('  Check Gen-6 implementation and tracker recording mechanism.')

print('\n' + '=' * 70)
