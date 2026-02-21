#!/usr/bin/env python3
"""Quick check of retirement conditions without emojis."""

import json
from pathlib import Path

law_file = Path('nostall_os/state/law.json')
tracker_file = Path('nostall_os/state/law_application_tracker.json')

if law_file.exists() and tracker_file.exists():
    with open(law_file, 'r', encoding='utf-8') as f:
        law_data = json.load(f)
    
    with open(tracker_file, 'r', encoding='utf-8') as f:
        tracker = json.load(f)
    
    laws = law_data.get("discovered_laws", [])
    
    # Check for conditions
    condition1 = 0
    condition2 = 0
    condition3 = 0
    
    for law in laws:
        law_id = law.get("law_id")
        confidence = law.get("confidence", 0.5)
        success_count = law.get("success_count", 0)
        failure_count = law.get("failure_count", 0)
        recent_success = law.get("recent_success_cycles", [])
        
        total_apps = success_count + failure_count
        if total_apps == 0:
            continue
        
        if confidence < 0.45:
            condition1 += 1
        
        if len(recent_success) >= 3:
            if sum(recent_success[-3:]) == 0:
                condition2 += 1
        
        if failure_count > 0 and success_count < (failure_count * 0.5):
            condition3 += 1
    
    print("[RETIREMENT CONDITIONS CHECK]")
    print(f"Total laws: {len(laws)}")
    applied = sum(1 for l in laws if l.get('success_count', 0) + l.get('failure_count', 0) > 0)
    print(f"Laws with attempt data: {applied}")
    print(f"Condition 1 (conf < 0.45): {condition1}")
    print(f"Condition 2 (recent 3 = 0): {condition2}")
    print(f"Condition 3 (success < fail*0.5): {condition3}")
    print(f"TOTAL TO RETIRE: {condition1 + condition2 + condition3}")
    
    # Show sample applied law
    applied_laws = [l for l in laws if l.get('success_count', 0) + l.get('failure_count', 0) > 0]
    if applied_laws:
        sample = applied_laws[0]
        print(f"\nSample applied law:")
        print(f"  confidence: {sample.get('confidence', 0.5):.3f}")
        print(f"  success_count: {sample.get('success_count', 0)}")
        print(f"  failure_count: {sample.get('failure_count', 0)}")
        print(f"  recent_success_cycles: {sample.get('recent_success_cycles', [])}")
