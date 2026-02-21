#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Direct test: Call nostall_parallel_runner's _execute_gen6_law_application
"""

import json
from pathlib import Path
from nostall_parallel_runner import _execute_gen6_law_application

print('[DIRECT GEN-6 EXECUTION]')

learning_state = {
    "dependency_graph_status": {
        "redundancy_gradient": 0.0,
        "delta_trend": 0.0,
    }
}

_execute_gen6_law_application(learning_state, "test draft", 0.1)

print('Execution complete')

# Check tracker
tracker_file = Path('nostall_os/state/law_application_tracker.json')
if tracker_file.exists():
    t = json.load(open(tracker_file, 'r', encoding='utf-8'))
    sr_count = len(t.get('success_rates', {}))
    print('Tracker success_rates: %d' % sr_count)
    if sr_count > 0:
        print('SUCCESS! Tracker populated')
        sr_items = list(t['success_rates'].items())[:3]
        for law_id, rate in sr_items:
            print('  %s: %f' % (law_id, rate))
else:
    print('Tracker not created')
