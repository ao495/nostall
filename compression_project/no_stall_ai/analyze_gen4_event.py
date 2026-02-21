#!/usr/bin/env python
"""
Gen-4 Event Analysis Script

When Gen-4 fires (observation_cycle_count=40):
- Confidence updates WILL occur (Bayesian selection)
- First law retirements WILL happen
- Family tree will show "winners" and "losers"

This script captures those historical moments.
"""

import json
from pathlib import Path
from typing import Dict, List

def analyze_gen4_event():
    """Analyze Gen-4 execution and retirement patterns"""
    
    evo_file = Path("nostall_os/state/law_evolution_history.json")
    law_file = Path("nostall_os/state/law.json")
    tracker_file = Path("nostall_os/state/law_application_tracker.json")
    
    if not evo_file.exists():
        print("Evolution history not found")
        return
    
    with open(evo_file, encoding='utf-8') as f:
        evo_history = json.load(f)
    
    gens = evo_history.get("generation_timeline", [])
    if len(gens) < 4:
        print(f"Gen-4 not yet fired (only {len(gens)} generations)")
        return
    
    gen4 = gens[-1]
    if gen4.get("generation") != 4:
        print("Latest generation is not Gen-4")
        return
    
    print("\n" + "=" * 70)
    print("🎉 GEN-4 HISTORICAL EVENT ANALYSIS 🎉")
    print("=" * 70)
    
    # Basic metrics
    print(f"\nTimestamp: {gen4.get('timestamp')}")
    print(f"Population: {gen4.get('laws_before')} → {gen4.get('laws_after')} laws")
    print(f"Net change: {gen4.get('laws_after') - gen4.get('laws_before'):+d}")
    print(f"Mutations: {gen4.get('mutations_created')}")
    print(f"Retirements: {gen4.get('retired')} ⭐ FIRST MAJOR EXTINCTION EVENT")
    
    # Confidence shift
    conf_before = gen4.get('avg_confidence_before', 0)
    conf_after = gen4.get('avg_confidence_after', 0)
    conf_delta = gen4.get('confidence_delta', 0)
    
    print(f"\nConfidence Analysis:")
    print(f"  Before: {conf_before:.4f}")
    print(f"  After:  {conf_after:.4f}")
    print(f"  Delta:  {conf_delta:+.4f} ← Bayesian selection evidence!")
    
    # High performers
    high_perf = gen4.get('high_performers', 0)
    print(f"\nHigh Performers: {high_perf}/99 laws (before Gen-4)")
    print(f"That's {high_perf/99*100:.1f}% of population (selective breeding pool)")
    
    # Top laws
    top_laws = gen4.get('top_laws', [])
    print(f"\nTop 3 Law Families (by confidence):")
    for i, law in enumerate(top_laws[:3], 1):
        print(f"{i}. {law.get('name')} ({law.get('law_id')[:15]}...)")
        print(f"   Confidence: {law.get('confidence'):.4f}")
        print(f"   Success Rate: {law.get('success_rate'):.4f} ← First real fitness data!")
    
    # Retirement log
    retirements = evo_history.get("retirement_log", [])
    gen4_retirements = [r for r in retirements if r.get('generation') == 4]
    
    if gen4_retirements:
        print(f"\n[RETIRED LAWS - Extinction Summary]")
        print(f"Total retired: {len(gen4_retirements)}")
        
        # Analyze retirement reasons
        reasons = {}
        for r in gen4_retirements:
            reason = r.get('reason', 'unknown')
            reasons[reason] = reasons.get(reason, 0) + 1
        
        print(f"Retirement Reasons:")
        for reason, count in sorted(reasons.items(), key=lambda x: x[1], reverse=True):
            print(f"  - {reason}: {count}")
            if count <= 3:  # Show specific cases
                for r in gen4_retirements:
                    if r.get('reason') == reason:
                        print(f"    • {r.get('law_id')[:20]}... (confidence={r.get('final_confidence', '?'):.3f})")
    
    print("\n" + "=" * 70)
    print("EVOLUTIONARY SIGNIFICANCE:")
    print("-" * 70)
    print("Gen-4 marks the FIRST instance of empirical selection.")
    print("Laws are now competing based on REAL success data.")
    print("Population begins to specialize towards high-fitness patterns.")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    analyze_gen4_event()
