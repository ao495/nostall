#!/usr/bin/env python3
"""Check tracker data."""

import json
from pathlib import Path

tracker_file = Path('nostall_os/state/law_application_tracker.json')
with open(tracker_file, 'r', encoding='utf-8') as f:
    tracker = json.load(f)

success_counts = tracker.get('success_counts', {})
total_counts = tracker.get('total_counts', {})

if success_counts:
    first_law_id = list(success_counts.keys())[0]
    print(f"First law_id: {first_law_id}")
    print(f"  success_count: {success_counts.get(first_law_id)}")
    print(f"  total_count: {total_counts.get(first_law_id)}")
    print(f"  failure_count: {total_counts.get(first_law_id, 0) - success_counts.get(first_law_id, 0)}")

    print("\nLaws with high failure counts:")
    count = 0
    for law_id in list(success_counts.keys())[:100]:
        total = total_counts.get(law_id, 0)
        success = success_counts.get(law_id, 0)
        failure = total - success
        if failure > 0:
            print(f"  {law_id}: success={success}, failure={failure}, total={total}")
            count += 1
            if count >= 10:
                break
