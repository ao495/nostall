#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Debug: Check if Gen-6 should_apply_laws condition is met"""

import json
from pathlib import Path
from gen6_law_application import Gen6LawApplicationEngine

law_file = Path('nostall_os/state/law.json')
tracker_file = Path('nostall_os/state/law_application_tracker.json')

print('[GEN-6 DEBUG]')
print('Law file exists:', law_file.exists())
print('Tracker file exists:', tracker_file.exists())

if law_file.exists():
    laws = json.load(open(law_file, 'r', encoding='utf-8'))
    print('Laws count:', len(laws.get('discovered_laws', [])))

gen6 = Gen6LawApplicationEngine(law_file, tracker_file)
print('Gen-6 loaded laws:', len(gen6.applicator.laws))
print('should_apply_laws() result:', gen6.should_apply_laws())

# Also check tracker loading
print('Tracker success_rates:', len(gen6.tracker.success_rates))
print('Tracker total_applications:', len(gen6.tracker.total_applications))
