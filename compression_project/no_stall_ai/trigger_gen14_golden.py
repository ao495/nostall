#!/usr/bin/env python3
"""
Trigger Gen-14 with the golden 3-condition retirement rules active.

This will:
1. Increment observation_cycle_count to trigger Gen-7 → Gen-14
2. Execute the evolution with new retirement logic
3. Verify retirements occurred as expected
"""

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
STATE_DIR = ROOT_DIR / "nostall_os" / "state"

def increment_to_gen14_trigger():
    """Increment observation_cycle_count to next Gen-7 trigger (multiple of 10)."""
    
    learning_state_file = STATE_DIR / "learning_state.json"
    
    if not learning_state_file.exists():
        print("❌ learning_state.json not found")
        return False
    
    with open(learning_state_file, 'r', encoding='utf-8') as f:
        state = json.load(f)
    
    current = state.get("observation_cycle_count", 0)
    
    # Find next Gen-7 trigger point (multiple of 10)
    next_trigger = ((current // 10) + 1) * 10
    
    print(f"\n[Cycle Preparation]")
    print(f"Current observation_cycle_count: {current}")
    print(f"Next Gen-7 trigger: {next_trigger}")
    
    state["observation_cycle_count"] = next_trigger
    
    with open(learning_state_file, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    
    print(f"✅ Set observation_cycle_count to {next_trigger}")
    return True

def execute_evolution():
    """Execute Gen-7 evolution directly."""
    
    try:
        from nostall_parallel_runner import _execute_gen7_law_evolution
        
        print("\n[Executing Gen-7 Evolution]")
        
        learning_state_file = STATE_DIR / "learning_state.json"
        with open(learning_state_file, 'r', encoding='utf-8') as f:
            learning_state = json.load(f)
        
        # Execute
        _execute_gen7_law_evolution(learning_state)
        
        # Save state
        with open(learning_state_file, 'w', encoding='utf-8') as f:
            json.dump(learning_state, f, ensure_ascii=False, indent=2)
        
        print("✅ Gen-7 evolution executed")
        return True
        
    except Exception as e:
        print(f"❌ Evolution error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("="*70)
    print("🧬 TRIGGER GEN-14 WITH GOLDEN RETIREMENT RULES")
    print("="*70)
    
    # Step 1: Prepare
    if not increment_to_gen14_trigger():
        sys.exit(1)
    
    # Step 2: Execute
    if not execute_evolution():
        sys.exit(1)
    
    print("\n" + "="*70)
    print("✅ Gen-14 trigger complete!")
    print("   Now run: python verify_golden_retirement.py")
    print("="*70)
