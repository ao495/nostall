#!/usr/bin/env python
# -*- coding: utf-8 -*-
import json

tracker = json.load(open('nostall_os/state/law_application_tracker.json', 'r', encoding='utf-8'))
print('[TRACKER STRUCTURE]')
print('Keys:', list(tracker.keys()))
print('')
print('success_rates keys count:', len(tracker.get('success_rates', {})))
print('total_counts keys count:', len(tracker.get('total_counts', {})))
print('application_log entries:', len(tracker.get('application_log', [])))
print('')

if tracker.get('success_rates'):
    sample_entries = list(tracker.get('success_rates', {}).items())[:3]
    print('[SAMPLE ENTRIES]')
    for law_id, rate in sample_entries:
        total = tracker.get('total_counts', {}).get(law_id, 0)
        print('  law_id=%s, success_rate=%s, total=%s' % (law_id, rate, total))
else:
    print('WARNING: success_rates is empty!')

# laws.json との比較
laws = json.load(open('nostall_os/state/law.json', 'r', encoding='utf-8'))
law_ids = set(l.get('law_id') for l in laws.get('discovered_laws', []))
tracker_ids = set(tracker.get('success_rates', {}).keys())

print('')
print('[ID MATCHING]')
print('Laws in law.json: %d' % len(law_ids))
print('Laws in tracker: %d' % len(tracker_ids))
print('Overlap: %d' % len(law_ids & tracker_ids))
print('Laws without tracker data: %d' % len(law_ids - tracker_ids))
print('Tracker data for unknown laws: %d' % len(tracker_ids - law_ids))

# 最初の law.json の law_id を確認
first_law = laws['discovered_laws'][0]
first_law_id = first_law.get('law_id')
print('')
print('[FIRST LAW CHECK]')
print('law.json[0] law_id: %s' % first_law_id)
print('In tracker? %s' % (first_law_id in tracker_ids))
if first_law_id in tracker_ids:
    print('Success rate: %s' % tracker['success_rates'][first_law_id])
