#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Light-weight Gen-7 verification: 
Check current tracker state and run Gen-7 once to see if confidence updates work
"""

import json
from pathlib import Path
from gen7_law_evolver import Gen7LawEvolver

tracker_file = Path('nostall_os/state/law_application_tracker.json')
law_file = Path('nostall_os/state/law.json')

print('=' * 70)
print('GEN-7 CONFIDENCE UPDATE VERIFICATION')
print('=' * 70)

# Load current state
tracker = json.load(open(tracker_file, 'r', encoding='utf-8'))
laws = json.load(open(law_file, 'r', encoding='utf-8'))

print('\n[CURRENT STATE]')
sr_count = len(tracker.get('success_rates', {}))
print('  Tracker entries (success_rates): %d' % sr_count)
print('  Laws in law.json: %d' % len(laws.get('discovered_laws', [])))

if sr_count > 0:
    sr_values = list(tracker.get('success_rates', {}).values())
    positive = len([v for v in sr_values if v > 0])
    print('  Positive success_rates: %d / %d' % (positive, len(sr_values)))
    if positive > 0:
        print('  -> Good! Gen-7 should be able to update confidence')
else:
    print('  -> Tracker is empty! Gen-7 will skip all confidence updates.')

# Initialize Gen-7
print('\n[RUNNING GEN-7]')
evolver = Gen7LawEvolver(str(law_file), str(tracker_file))
print('  Current generation: %d' % evolver.current_generation)

# Run one evolution
print('  Executing generation evolution...')
result = evolver.evolve_generation()

print('\n[RESULT]')
print('  Success: %s' % result.get('success'))
print('  Generation: %d' % result.get('generation'))
print('  Laws: %d -> %d' % (result.get('laws_before'), result.get('laws_after')))
print('  Mutations created: %d' % result.get('mutations_created'))
print('  Laws retired: %d' % result.get('retired'))
print('  Confidence updates: %d' % result.get('confidence_updates'))
print('  Avg confidence shift: %+.4f' % result.get('avg_confidence_shift', 0))

if result.get('confidence_updates', 0) > 0:
    print('\n  ✓ SUCCESS! Confidence updates were applied!')
    print('    Gen-7 is now functioning correctly.')
else:
    print('\n  ✗ FAILURE: No confidence updates applied.')
    print('    Tracker likely still empty - check Gen-6.')

print('\n' + '=' * 70)
