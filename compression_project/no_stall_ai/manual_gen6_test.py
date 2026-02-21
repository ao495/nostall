#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Simple test: Can we manually call Gen-6 and record?
"""

import json
from pathlib import Path
from gen6_law_application import Gen6LawApplicationEngine

print('[MANUAL GEN-6 TEST]')

law_file = Path('nostall_os/state/law.json')
tracker_file = Path('nostall_os/state/law_application_tracker.json')

# Init Gen-6
gen6 = Gen6LawApplicationEngine(law_file, tracker_file)
print('Gen-6 loaded laws: %d' % len(gen6.applicator.laws))
print('should_apply_laws: %s' % gen6.should_apply_laws())

if gen6.should_apply_laws():
    # Try to propose refactoring (empty state, should fail gracefully)
    current_state = {
        "redundancy_gradient": 0.0,
        "structural_delta_direction": "-",
    }
    recommendations = gen6.propose_refactoring("", current_state)
    print('Recommendations: %d' % len(recommendations))
    
    # Now persist
    print('Persisting state...')
    result = gen6.persist_state()
    print('Persist result: %s' % result)
    
    # Check tracker
    if tracker_file.exists():
        t = json.load(open(tracker_file, 'r', encoding='utf-8'))
        sr_count = len(t.get('success_rates', {}))
        print('Tracker success_rates after persist: %d' % sr_count)
else:
    print('ERROR: Gen-6 not ready')
