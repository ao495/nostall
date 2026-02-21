#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Real-time tracker polling: Check if observation_cycle populates law_application_tracker
"""

import json
import time
from pathlib import Path

tracker_file = Path('nostall_os/state/law_application_tracker.json')

print('=' * 70)
print('TRACKER POLLING (waiting for observation_cycle to populate)')
print('=' * 70)

last_count = 0
for poll_num in range(60):  # Poll for up to 30 minutes (60 * 30 sec)
    time.sleep(30)  # Check every 30 seconds
    
    if tracker_file.exists():
        try:
            tracker = json.load(open(tracker_file, 'r', encoding='utf-8'))
            sr_count = len(tracker.get('success_rates', {}))
            tc_count = len(tracker.get('total_counts', {}))
            app_count = len(tracker.get('application_log', []))
            
            if sr_count > last_count:
                print(f'[Poll #{poll_num+1}] SUCCESS_RATES: {sr_count} (was {last_count}) ✓')
                print(f'           TOTAL_COUNTS: {tc_count}')
                print(f'           APPLICATIONS: {app_count}')
                last_count = sr_count
                
                # Show samples
                if sr_count > 0:
                    sample = list(tracker['success_rates'].items())[:3]
                    print(f'           Samples:')
                    for law_id, rate in sample:
                        print(f'             - {law_id}: {rate}')
            else:
                print(f'[Poll #{poll_num+1}] No change. Entries: {sr_count}')
            
            # Early exit if tracker has data
            if sr_count > 0:
                print('\n✓ Tracker populated! Ready for Gen-7 verification.')
                break
        except Exception as e:
            print(f'[Poll #{poll_num+1}] Error reading tracker: {e}')
    else:
        print(f'[Poll #{poll_num+1}] Tracker file not yet created')

print('=' * 70)
