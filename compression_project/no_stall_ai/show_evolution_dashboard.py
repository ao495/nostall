#!/usr/bin/env python
"""
Real-time Evolution Dashboard
Shows current status of law evolution and Gen-4 predictions
"""

import json
from pathlib import Path
from datetime import datetime

def show_evolution_dashboard():
    """Display current evolution state"""
    
    state_file = Path("nostall_os/state/learning_state.json")
    law_file = Path("nostall_os/state/law.json")
    evo_file = Path("nostall_os/state/law_evolution_history.json")
    
    # Load data
    try:
        with open(state_file, encoding='utf-8') as f:
            state = json.load(f)
        with open(law_file, encoding='utf-8') as f:
            law_data = json.load(f)
        with open(evo_file, encoding='utf-8') as f:
            evo = json.load(f)
    except Exception as e:
        print(f"Error loading files: {e}")
        return
    
    obs_count = state.get("observation_cycle_count", 0)
    total_laws = len(law_data.get("discovered_laws", []))
    gens = evo.get("generation_timeline", [])
    latest_gen = gens[-1] if gens else {}
    
    print("\n" + "=" * 70)
    print("EVOLUTION DASHBOARD")
    print("=" * 70)
    
    # Current status
    print(f"\n[Current Time] {datetime.now().isoformat()}")
    print(f"[Observation Cycle] {obs_count}/40")
    print(f"[Total Generations] {len(gens)}")
    print(f"[Total Laws] {total_laws}")
    print(f"[Status] {'🔄 Cycles running' if obs_count < 40 else '⏳ Gen-4 should have fired'}")
    
    # Progress bar
    progress = min(obs_count, 40)
    bar = "█" * (progress // 4) + "░" * ((40 - progress) // 4)
    print(f"\n[Gen-4 Progress] {bar} {progress}/40")
    
    # Latest generation stats
    if latest_gen:
        print(f"\n[Latest Generation] Gen-{latest_gen.get('generation')}")
        print(f"  Laws: {latest_gen.get('laws_before')} → {latest_gen.get('laws_after')}")
        print(f"  Mutations: {latest_gen.get('mutations_created')}")
        print(f"  Retirements: {latest_gen.get('retired')}")
        print(f"  Confidence Δ: {latest_gen.get('confidence_delta', 0):+.4f}")
    
    # Prediction
    if obs_count < 40:
        cycles_left = 40 - obs_count
        print(f"\n[Gen-4 Prediction]")
        print(f"  Cycles remaining: {cycles_left}")
        print(f"  ETA: ~{cycles_left * 2.5:.0f} minutes")
        print(f"  Expected outcome:")
        print(f"    - 5-10 law retirements")
        print(f"    - Confidence distribution shift (bimodal)")
        print(f"    - 25-35 new mutations")
    else:
        print(f"\n[Gen-4 Status] 🎉 SHOULD HAVE FIRED")
        print(f"  Check law_evolution_history.json for results")
    
    print("\n" + "=" * 70 + "\n")


if __name__ == "__main__":
    show_evolution_dashboard()
