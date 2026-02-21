#!/usr/bin/env python
"""
Automated Gen-4 Analysis Pipeline
Runs when Gen-4 is detected
"""

import json
from pathlib import Path
import subprocess
import sys

def detect_gen4():
    """Check if Gen-4 has fired"""
    evo_file = Path("nostall_os/state/law_evolution_history.json")
    if not evo_file.exists():
        return False, 0
    
    try:
        with open(evo_file, encoding='utf-8') as f:
            evo = json.load(f)
        gens = evo.get("generation_timeline", [])
        if not gens:
            return False, 0
        
        latest = gens[-1]
        is_gen4 = latest.get("generation") == 4
        return is_gen4, len(gens)
    except:
        return False, 0

def run_analysis():
    """Run all Gen-4 analysis scripts"""
    
    print("\n" + "=" * 70)
    print("🎉 GEN-4 FIRED! RUNNING AUTOMATED ANALYSIS...")
    print("=" * 70)
    
    # 1. Show dashboard
    print("\n[1/4] Event Dashboard...")
    try:
        subprocess.run([sys.executable, "show_evolution_dashboard.py"], timeout=30)
    except Exception as e:
        print(f"  Dashboard error: {e}")
    
    # 2. Gen-4 event analysis
    print("\n[2/4] Gen-4 Event Analysis...")
    try:
        subprocess.run([sys.executable, "analyze_gen4_event.py"], timeout=30)
    except Exception as e:
        print(f"  Analysis error: {e}")
    
    # 3. Success rate analysis
    print("\n[3/4] Success Rate & Family Tree Analysis...")
    try:
        result = subprocess.run([sys.executable, "success_rate_analyzer.py"], 
                              capture_output=True, timeout=60)
        if result.returncode == 0:
            print("  ✓ Exported: success_analysis_report.md")
            print("  ✓ Exported: family_tree_success.json")
        else:
            print("  ⚠ Success rate analysis completed with warnings")
    except Exception as e:
        print(f"  Analysis error: {e}")
    
    # 4. Regenerate visualizations
    print("\n[4/4] Regenerating Evolution Visualizations...")
    try:
        result = subprocess.run([sys.executable, "gen7_evolution_visualizer.py"],
                              capture_output=True, timeout=120)
        if result.returncode == 0:
            print("  ✓ Charts regenerated with Gen-4 data")
        else:
            print("  ⚠ Visualization completed with warnings")
    except Exception as e:
        print(f"  Visualization error: {e}")
    
    print("\n" + "=" * 70)
    print("✅ ANALYSIS COMPLETE")
    print("=" * 70)
    print("\nGenerated files:")
    print("  - success_analysis_report.md (success rate rankings)")
    print("  - family_tree_success.json (lineage analysis)")
    print("  - evolution_*.png (updated charts)")
    print("  - law_evolution_report.md (generation statistics)")
    print()


def main():
    is_gen4, gen_count = detect_gen4()
    
    if is_gen4:
        print(f"\n✅ Gen-4 detected! (Generation {gen_count} total)")
        run_analysis()
    else:
        print(f"\n⏳ Gen-4 not yet detected (Generation {gen_count})")
        print("   Run this script again after Gen-4 fires")


if __name__ == "__main__":
    main()
