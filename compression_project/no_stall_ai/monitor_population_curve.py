#!/usr/bin/env python3
"""
Monitor and record population curve across generations.
Tracks: population size, mutations, retirements, and soft cap metrics.
"""

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"

def record_population_curve():
    """Extract and display population dynamics."""
    
    evolution_file = STATE_DIR / "law_evolution_history.json"
    
    if not evolution_file.exists():
        print("Evolution file not found")
        return
    
    with open(evolution_file, 'r', encoding='utf-8') as f:
        evo_data = json.load(f)
    
    timeline = evo_data.get("generation_timeline", [])
    
    print("=" * 100)
    print("POPULATION CURVE & SOFT CAP METRICS")
    print("=" * 100)
    print(f"\nTotal generations: {len(timeline)}\n")
    
    # Create CSV-style table
    print(f"{'Gen':>4} {'Pop':>6} {'Delta':>6} {'Mut':>6} {'Ret':>6} {'Cap':>6} {'Factor':>8} {'AdjRate':>8} {'Conf':>7}")
    print("-" * 100)
    
    for gen_record in timeline:
        gen = gen_record.get("generation", "?")
        pop_before = gen_record.get("laws_before", 0)
        pop_after = gen_record.get("laws_after", 0)
        delta = pop_after - pop_before
        mutations = gen_record.get("mutations_created", 0)
        retired = gen_record.get("retired", 0)
        conf_delta = gen_record.get("confidence_delta", 0)
        
        # Extract population control metrics
        pop_ctrl = gen_record.get("population_control", {})
        cap = pop_ctrl.get("population_cap", None)
        factor = pop_ctrl.get("cap_factor", None)
        adj_rate = pop_ctrl.get("adjusted_mutation_rate", None)
        
        # Format numbers
        cap_str = f"{cap}" if cap is not None else "N/A"
        factor_str = f"{factor:.3f}" if factor is not None else "N/A"
        adj_rate_str = f"{adj_rate:.3f}" if adj_rate is not None else "N/A"
        
        print(f"Gen-{gen:<1} {pop_after:>6} {delta:>+6} {mutations:>6} {retired:>6} {cap_str:>6} {factor_str:>8} {adj_rate_str:>8} {conf_delta:>+7.4f}")
    
    # Analysis
    print("\n" + "=" * 100)
    print("ANALYSIS")
    print("=" * 100)
    
    if timeline:
        latest = timeline[-1]
        first = timeline[0]
        
        total_growth = latest.get("laws_after", 0) - first.get("laws_before", 0)
        total_mutations = sum(g.get("mutations_created", 0) for g in timeline)
        total_retired = sum(g.get("retired", 0) for g in timeline)
        
        print(f"\nTotal population change: {first.get('laws_before', 0)} → {latest.get('laws_after', 0)} ({total_growth:+d})")
        print(f"Total mutations created: {total_mutations}")
        print(f"Total laws retired: {total_retired}")
        print(f"Net change: {total_mutations} - {total_retired} = {total_mutations - total_retired}")
        
        # Check if cap is active
        cap_active = any(
            g.get("population_control", {}).get("cap_factor", 1.0) < 1.0 
            for g in timeline[-3:]  # Last 3 generations
        )
        
        print(f"\nSoft cap active: {'YES' if cap_active else 'NO'}")
        
        # Population trend
        last_pop = latest.get("laws_after", 0)
        if len(timeline) >= 2:
            prev_pop = timeline[-2].get("laws_after", 0)
            growth_rate = (last_pop - prev_pop) / prev_pop * 100 if prev_pop > 0 else 0
            print(f"Recent growth rate: {growth_rate:+.1f}%")
    
    print("\n" + "=" * 100)

if __name__ == "__main__":
    record_population_curve()
