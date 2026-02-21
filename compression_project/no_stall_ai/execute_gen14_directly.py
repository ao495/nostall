#!/usr/bin/env python3
"""
Execute Gen-14 directly with golden retirement rules.

Will directly call Gen-7 evolution engine without cycle counter issues.
"""

import json
from pathlib import Path
from gen7_law_evolver import Gen7LawEvolver

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"

def execute_gen14_directly():
    """Execute Gen-14 evolution directly."""
    
    print("="*70)
    print("🧬 EXECUTE GEN-14 WITH GOLDEN RETIREMENT RULES")
    print("="*70)
    
    law_file = STATE_DIR / "law.json"
    tracker_file = STATE_DIR / "law_application_tracker.json"
    
    if not law_file.exists() or not tracker_file.exists():
        print("❌ Law files not found")
        return False
    
    try:
        print("\n[Loading Gen-7 Evolver]")
        evolver = Gen7LawEvolver(
            law_file=str(law_file),
            tracker_file=str(tracker_file),
            output_dir=str(STATE_DIR)
        )
        
        print(f"Loaded {len(evolver.laws)} laws from law pool")
        print(f"Current generation: Gen-{evolver.current_generation}")
        
        print("\n[Executing Evolution]")
        result = evolver.evolve_generation()
        
        print("\n✅ Evolution completed:")
        print(f"   Generation: Gen-{result['generation']}")
        print(f"   Laws: {result['laws_before']} → {result['laws_after']}")
        print(f"   Mutations created: {result['mutations_created']}")
        print(f"   Laws retired: {result['retired']}")
        print(f"   Confidence shift: {result['avg_confidence_shift']:+.6f}")
        
        if result['retired'] > 0:
            print(f"\n✅ DARWIN SELECTION ACTIVATED!")
            print(f"   {result['retired']} laws were retired")
            retired_laws = result.get('retired_laws', [])
            if retired_laws:
                print(f"\n   Sample retirement reasons:")
                for ret in retired_laws[:3]:
                    print(f"   - {ret.get('reason', 'unknown')}")
        else:
            print(f"\n⚠️  No retirements occurred")
        
        return result['retired'] > 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = execute_gen14_directly()
    print("\n" + "="*70)
    if success:
        print("🎉 Now run: python verify_golden_retirement.py")
    print("="*70)
