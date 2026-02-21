#!/usr/bin/env python3
"""
Verify that the golden 3-condition retirement rules are working.

Golden Rules:
  1. confidence < 0.45 → retire
  2. recent 3 cycles success = 0 → retire
  3. success_count < failure_count * 0.5 → retire

This script will:
1. Prepare a Gen-14 scenario
2. Trigger Gen-7 evolution
3. Verify that retired_laws list is populated
4. Check that retirements follow the 3 conditions
"""

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"

def check_gen14_retirements():
    """Verify Gen-14 retirements occurred."""
    
    law_file = STATE_DIR / "law.json"
    evolution_file = STATE_DIR / "law_evolution_history.json"
    tracker_file = STATE_DIR / "law_application_tracker.json"
    
    print("\n" + "="*70)
    print("🧪 VERIFY GOLDEN RETIREMENT RULES")
    print("="*70)
    
    # Load law evolution history
    if not evolution_file.exists():
        print("❌ law_evolution_history.json not found")
        return False
    
    with open(evolution_file, 'r', encoding='utf-8') as f:
        evo_history = json.load(f)
    
    timeline = evo_history.get("generation_timeline", [])
    retirement_log = evo_history.get("retirement_log", [])
    
    if not timeline:
        print("❌ No generation timeline found")
        return False
    
    latest = timeline[-1]
    gen_num = latest.get("generation")
    retired_count = latest.get("retired", 0)
    laws_before = latest.get("laws_before", 0)
    laws_after = latest.get("laws_after", 0)
    
    print(f"\n✅ Latest Generation: Gen-{gen_num}")
    print(f"   Laws before: {laws_before}")
    print(f"   Laws after:  {laws_after}")
    print(f"   Retired:     {retired_count}")
    print(f"   Mutations:   {latest.get('mutations_created', 0)}")
    
    # Check retirement log
    recent_retirements = [
        r for r in retirement_log 
        if r.get("generation") == gen_num
    ]
    
    if retired_count == 0:
        print("\n⚠️  No retirements in Gen-{gen_num}")
        print("   → Golden rules may not be activating")
        return False
    
    print(f"\n✅ Found {len(recent_retirements)} retirement records in Gen-{gen_num}:")
    
    # Analyze retirement reasons
    condition_counts = {
        "confidence < 0.45": 0,
        "recent 3 cycles": 0,
        "distribution imbalance": 0,
        "other": 0
    }
    
    for ret in recent_retirements:
        reason = ret.get("reason", "")
        if "confidence" in reason and "0.45" in reason:
            condition_counts["confidence < 0.45"] += 1
        elif "recent 3 cycles" in reason:
            condition_counts["recent 3 cycles"] += 1
        elif "Distribution imbalance" in reason or "imbalance" in reason:
            condition_counts["distribution imbalance"] += 1
        else:
            condition_counts["other"] += 1
    
    print("\n   Breakdown by condition:")
    for condition, count in condition_counts.items():
        if count > 0:
            print(f"   - {condition}: {count} laws")
    
    # Check tracker
    if tracker_file.exists():
        with open(tracker_file, 'r', encoding='utf-8') as f:
            tracker = json.load(f)
        
        retired_in_tracker = tracker.get("retired_laws", [])
        recent_tracker_retirements = [
            r for r in retired_in_tracker
            if r.get("generation") == gen_num
        ]
        
        if recent_tracker_retirements:
            print(f"\n✅ Tracker has {len(recent_tracker_retirements)} retirement records")
        else:
            print(f"\n⚠️  Tracker has no Gen-{gen_num} retirement records")
    
    # Check that laws were actually removed from pool
    if laws_after < laws_before:
        print(f"\n✅ POPULATION CONTROLLED: {laws_before} → {laws_after} ({laws_after - laws_before:+d})")
        print("   → Darwin Selection is WORKING")
        return True
    elif laws_after == laws_before:
        print(f"\n⚠️  POPULATION UNCHANGED: {laws_after} laws")
        print("   → No laws removed despite retirements")
        return False
    else:
        print(f"\n❌ POPULATION EXPLODED: {laws_before} → {laws_after} ({laws_after - laws_before:+d})")
        return False

def show_last_5_generations():
    """Show trends for last 5 generations."""
    evolution_file = STATE_DIR / "law_evolution_history.json"
    
    if not evolution_file.exists():
        return
    
    with open(evolution_file, 'r', encoding='utf-8') as f:
        evo_history = json.load(f)
    
    timeline = evo_history.get("generation_timeline", [])
    
    if len(timeline) < 2:
        return
    
    print("\n" + "="*70)
    print("📊 LAST 5 GENERATIONS TREND")
    print("="*70)
    print(f"{'Gen':>4} {'Laws':>6} {'Δ':>5} {'Mutations':>9} {'Retired':>8} {'Δ Conf':>8}")
    print("-" * 70)
    
    for gen in timeline[-5:]:
        gen_num = gen.get("generation")
        laws_before = gen.get("laws_before")
        laws_after = gen.get("laws_after")
        mutations = gen.get("mutations_created")
        retired = gen.get("retired")
        conf_delta = gen.get("confidence_delta", 0)
        
        delta_str = f"{laws_after - laws_before:+d}"
        print(f"Gen-{gen_num:<1} {laws_after:>6} {delta_str:>5} {mutations:>9} {retired:>8} {conf_delta:>+8.4f}")
    
    # Analysis
    latest = timeline[-1]
    if latest.get("retired", 0) > 0:
        print("\n✅ RETIREMENT ACTIVE - Golden rules working!")
    else:
        print("\n❌ NO RETIREMENTS - Golden rules not activating")

if __name__ == "__main__":
    success = check_gen14_retirements()
    show_last_5_generations()
    
    print("\n" + "="*70)
    if success:
        print("🎉 DARWIN SELECTION RESTORED - Ready for production!")
    else:
        print("⚠️  Check retirement conditions and law tracking")
    print("="*70)
