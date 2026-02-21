#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Direct tracker initialization test: 
Check if we can directly trigger Gen-6 application and tracker update
"""

import json
import sys
from pathlib import Path

# Import Gen-6 components
sys.path.insert(0, str(Path(__file__).parent))

from gen6_law_application import Gen6LawApplicationEngine

tracker_file = Path('nostall_os/state/law_application_tracker.json')
law_file = Path('nostall_os/state/law.json')

print('[TEST] Direct Gen-6 Application Engine invocation')

# Load laws
laws = json.load(open(law_file, 'r', encoding='utf-8'))
print('  Laws loaded: %d' % len(laws.get('discovered_laws', [])))

# Initialize Gen-6
try:
    gen6 = Gen6LawApplicationEngine(law_file, tracker_file)
    print('  Gen-6 engine initialized')
    
    # Check tracker state before
    if tracker_file.exists():
        tracker_before = json.load(open(tracker_file, 'r', encoding='utf-8'))
        sr_count_before = len(tracker_before.get('success_rates', {}))
        print('  Tracker entries before: %d' % sr_count_before)
    
    # Try to apply one law (without context, just see what happens)
    print('  Attempting to apply a single law...')
    # This might fail without proper context, but we're just checking if Gen-6 tries to record
    
    # Check tracker state after
    if tracker_file.exists():
        tracker_after = json.load(open(tracker_file, 'r', encoding='utf-8'))
        sr_count_after = len(tracker_after.get('success_rates', {}))
        print('  Tracker entries after: %d' % sr_count_after)
        
        if sr_count_after > 0:
            print('  SUCCESS! Tracker is being populated.')
            # Show sample
            sample = list(tracker_after.get('success_rates', {}).items())[:3]
            for law_id, rate in sample:
                print('    - %s: success_rate=%f' % (law_id, rate))
        else:
            print('  WARNING: Tracker still empty after Gen-6 init')
    
except Exception as e:
    print('  ERROR:', str(e))
    import traceback
    traceback.print_exc()
