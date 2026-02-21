#!/usr/bin/env python3
"""
Analyze why retirement rules aren't triggering.

Check law attributes to understand retirement conditions.
"""

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"

def analyze_law_retirement_conditions():
    """Analyze why laws aren't being retired."""
    
    law_file = STATE_DIR / "law.json"
    
    if not law_file.exists():
        print("❌ law.json not found")
        return
    
    print("="*70)
    print("🔍 ANALYZE LAW RETIREMENT CONDITIONS")
    print("="*70)
    
    with open(law_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    laws = data.get("discovered_laws", [])
    
    if not laws:
        print("❌ No laws found")
        return
    
    print(f"\nTotal laws: {len(laws)}\n")
    
    # Analyze conditions
    condition1_candidates = []  # confidence < 0.45
    condition2_candidates = []  # recent 3 cycles success = 0
    condition3_candidates = []  # success < failure * 0.5
    never_applied = 0
    
    for law in laws:
        law_id = law.get("law_id")
        confidence = law.get("confidence", 0.5)
        success_count = law.get("success_count", 0)
        failure_count = law.get("failure_count", 0)
        recent_success = law.get("recent_success_cycles", [])
        
        # Count never applied
        if success_count + failure_count == 0:
            never_applied += 1
            continue
        
        # Condition 1
        if confidence < 0.45:
            condition1_candidates.append({
                "law_id": law_id,
                "confidence": confidence,
                "success": success_count,
                "failure": failure_count
            })
        
        # Condition 2
        if len(recent_success) >= 3:
            recent3 = recent_success[-3:]
            if sum(recent3) == 0:
                condition2_candidates.append({
                    "law_id": law_id,
                    "recent3": recent3,
                    "success": success_count,
                    "failure": failure_count
                })
        
        # Condition 3
        if failure_count > 0 and success_count < (failure_count * 0.5):
            condition3_candidates.append({
                "law_id": law_id,
                "success": success_count,
                "failure": failure_count,
                "ratio": success_count / failure_count if failure_count > 0 else 0
            })
    
    print(f"Laws never applied: {never_applied}")
    print(f"Laws with attempt data: {len(laws) - never_applied}\n")
    
    print(f"Condition 1 (confidence < 0.45): {len(condition1_candidates)} laws")
    if condition1_candidates:
        for law in condition1_candidates[:3]:
            print(f"  - {law['law_id']}: conf={law['confidence']:.3f}")
    
    print(f"\nCondition 2 (recent 3 = 0): {len(condition2_candidates)} laws")
    if condition2_candidates:
        for law in condition2_candidates[:3]:
            print(f"  - {law['law_id']}: recent={law['recent3']}")
    
    print(f"\nCondition 3 (success < failure*0.5): {len(condition3_candidates)} laws")
    if condition3_candidates:
        for law in condition3_candidates[:3]:
            print(f"  - {law['law_id']}: success={law['success']}, failure={law['failure']}, ratio={law['ratio']:.2f}")
    
    # Analyze samples
    print("\n" + "="*70)
    print("SAMPLE LAWS WITH ATTEMPT DATA")
    print("="*70)
    
    applied_laws = [l for l in laws if l.get("success_count", 0) + l.get("failure_count", 0) > 0]
    
    if applied_laws:
        # Show distribution
        print(f"\nShowing first 10 laws with application data:\n")
        print(f"{'Law ID':<35} {'Conf':<8} {'Success':<10} {'Failure':<10}")
        print("-" * 70)
        
        for law in applied_laws[:10]:
            law_id = law.get("law_id", "unknown")[:35]
            conf = law.get("confidence", 0.5)
            success = law.get("success_count", 0)
            failure = law.get("failure_count", 0)
            print(f"{law_id:<35} {conf:<8.3f} {success:<10} {failure:<10}")

if __name__ == "__main__":
    analyze_law_retirement_conditions()
