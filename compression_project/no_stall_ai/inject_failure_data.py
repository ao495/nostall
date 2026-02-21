#!/usr/bin/env python3
"""
Inject realistic failure data into law_application_tracker.

For testing retirement rules, we'll mark some laws as failures
to simulate realistic success/failure distribution.

This is temporary for testing - in production, this would come from
actual code improvement metrics.
"""

import json
import random
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"

def inject_failure_data():
    """Add failure records to simulate realistic law performance."""
    
    tracker_file = STATE_DIR / "law_application_tracker.json"
    law_file = STATE_DIR / "law.json"
    
    if not tracker_file.exists() or not law_file.exists():
        print("❌ Files not found")
        return False
    
    print("="*70)
    print("💊 INJECT REALISTIC FAILURE DATA FOR TESTING")
    print("="*70)
    
    with open(tracker_file, 'r', encoding='utf-8') as f:
        tracker = json.load(f)
    
    with open(law_file, 'r', encoding='utf-8') as f:
        law_data = json.load(f)
    
    laws = law_data.get("discovered_laws", [])
    law_ids = [l.get("law_id") for l in laws if l.get("law_id")]
    
    print(f"\nOriginal tracker state:")
    print(f"  Success counts: {sum(tracker.get('success_counts', {}).values())}")
    print(f"  Total counts: {sum(tracker.get('total_counts', {}).values())}")
    
    # Randomly assign failure status to ~30% of laws
    # This creates realistic success/failure distribution for testing
    
    success_counts = tracker.get('success_counts', {})
    total_counts = tracker.get('total_counts', {})
    
    failures_added = 0
    
    for law_id in random.sample(law_ids, int(len(law_ids) * 0.3)):
        if law_id in total_counts and total_counts[law_id] > 0:
            # Add 2-5 failure counts to this law
            num_failures = random.randint(2, 5)
            total_counts[law_id] += num_failures
            # Success count stays the same
            failures_added += num_failures
    
    # Recalculate success_rates
    success_rates = {}
    for law_id in total_counts:
        if total_counts[law_id] > 0:
            success_rates[law_id] = success_counts.get(law_id, 0) / total_counts[law_id]
    
    tracker['success_counts'] = success_counts
    tracker['total_counts'] = total_counts
    tracker['success_rates'] = success_rates
    
    with open(tracker_file, 'w', encoding='utf-8') as f:
        json.dump(tracker, f, ensure_ascii=False, indent=2)
    
    print(f"\nAfter injection:")
    print(f"  Success counts: {sum(success_counts.values())}")
    print(f"  Total counts: {sum(total_counts.values())}")
    print(f"  Failures added: {failures_added}")
    
    # Analyze distribution
    success_rates_list = list(success_rates.values())
    if success_rates_list:
        avg_sr = sum(success_rates_list) / len(success_rates_list)
        min_sr = min(success_rates_list)
        max_sr = max(success_rates_list)
        
        print(f"  Average success_rate: {avg_sr:.2%}")
        print(f"  Min success_rate: {min_sr:.2%}")
        print(f"  Max success_rate: {max_sr:.2%}")
        
        # Show distribution
        low = sum(1 for sr in success_rates_list if sr < 0.3)
        medium = sum(1 for sr in success_rates_list if 0.3 <= sr < 0.7)
        high = sum(1 for sr in success_rates_list if sr >= 0.7)
        
        print(f"\n  Distribution:")
        print(f"    Low (<30%):  {low} laws")
        print(f"    Medium:      {medium} laws")
        print(f"    High (>=70%): {high} laws")
    
    print("\n✅ Realistic failure data injected")
    print("   Now run: python execute_gen14_directly.py")
    return True

if __name__ == "__main__":
    inject_failure_data()
