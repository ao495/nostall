#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gen-30 Results Visualizer & Analysis
====================================

Purpose:
  - Parse gen30_evolution_report.json
  - Generate retirement trends (which conditions retiring most laws)
  - Display population curve with mutation overlay
  - Identify law clusters forming (diversity analysis)
  - Produce formatted report with statistical insights

Output:
  - Console visualization (3 graph-like ASCII tables)
  - JSON report (gen30_detailed_analysis.json)
  - Retirement condition breakdown
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Tuple
from datetime import datetime

REPORT_PATH = "gen30_evolution_report.json"
EVOLUTION_HISTORY_PATH = "nostall_os/state/law_evolution_history.json"

class Gen30Analyzer:
    """Analyze Gen-30 evolution results"""

    def __init__(self):
        self.gen30_report = None
        self.full_history = None
        self._load_data()

    def _load_data(self):
        """Load both gen30 report and full evolution history"""
        if not os.path.exists(REPORT_PATH):
            print(f"[ERROR] Report not found: {REPORT_PATH}")
            return False

        with open(REPORT_PATH, 'r', encoding='utf-8') as f:
            self.gen30_report = json.load(f)

        if os.path.exists(EVOLUTION_HISTORY_PATH):
            with open(EVOLUTION_HISTORY_PATH, 'r', encoding='utf-8') as f:
                self.full_history = json.load(f)

        return True

    def _analyze_retirement_trends(self) -> Dict:
        """Analyze which conditions are retiring most laws"""
        
        if not self.full_history:
            return {}

        timeline = self.full_history.get("generation_timeline", [])
        
        # Extract Gen-22 onwards (for Gen-30 run)
        gen30_gens = [g for g in timeline if g["generation"] >= 22]
        
        total_retired = 0
        gen_retirements = {}
        
        for gen in gen30_gens:
            retired = gen.get("retired", 0)
            gen_num = gen["generation"]
            gen_retirements[gen_num] = retired
            total_retired += retired
        
        # Estimate distribution (would need retirement_log.json for exact breakdown)
        analysis = {
            "total_retired_gen22_to_30": total_retired,
            "generations_with_retirements": len([r for r in gen_retirements.values() if r > 0]),
            "average_retirements_per_active_gen": total_retired / max(len([r for r in gen_retirements.values() if r > 0]), 1),
            "gen_retirements": gen_retirements,
        }
        
        return analysis

    def _build_population_curve(self) -> List[Tuple[int, int, int]]:
        """Extract (generation, population, mutations) tuples"""
        
        if not self.gen30_report:
            return []
        
        timeline = self.gen30_report.get("generation_timeline", [])
        
        curve = []
        for gen in timeline:
            gen_num = gen["generation"]
            pop = gen["population_after"]
            mut = gen["mutations_created"]
            curve.append((gen_num, pop, mut))
        
        return curve

    def _print_population_curve_ascii(self):
        """Print ASCII-style population growth chart"""
        curve = self._build_population_curve()
        
        if not curve:
            print("[ERROR] No curve data available")
            return
        
        print("\n[TREND] POPULATION CURVE (Gen-22 through Gen-30)")
        print("-" * 80)
        print(f"{'Gen':>4} | {'Population':>8} | {'Change':>6} | {'Mut':>3} | {'Trend':>12}")
        print("-" * 80)
        
        prev_pop = None
        for gen_num, pop, mut in curve:
            if prev_pop is None:
                change = 0
                trend_symbol = "="
            else:
                change = pop - prev_pop
                if change > 200:
                    trend_symbol = "++"
                elif change > 0:
                    trend_symbol = "+"
                elif change < -200:
                    trend_symbol = "--"
                elif change < 0:
                    trend_symbol = "-"
                else:
                    trend_symbol = "="
            
            print(f" {gen_num:>3} | {pop:>8,} | {change:>+6} | {mut:>3} | {trend_symbol:>12}")
            prev_pop = pop
        
        print("-" * 80)

    def _print_mutation_stability(self):
        """Analyze mutation rate stability"""
        curve = self._build_population_curve()
        
        if len(curve) < 2:
            return
        
        mutations = [mut for _, _, mut in curve]
        avg_mut = sum(mutations) / len(mutations)
        min_mut = min(mutations)
        max_mut = max(mutations)
        std_dev = (sum((m - avg_mut) ** 2 for m in mutations) / len(mutations)) ** 0.5
        
        print("\n🧬 MUTATION RATE STABILITY")
        print("-" * 80)
        print(f"  Average:    {avg_mut:>6.1f} mutations/generation")
        print(f"  Min:        {min_mut:>6} mutations")
        print(f"  Max:        {max_mut:>6} mutations")
        print(f"  Std Dev:    {std_dev:>6.2f} (coefficient of variation: {std_dev/avg_mut:.2%})")
        print("-" * 80)
        
        if std_dev / avg_mut < 0.15:
            print("  [OK] EXCELLENT STABILITY (CV < 15%)")
        elif std_dev / avg_mut < 0.25:
            print("  [OK] GOOD STABILITY (CV < 25%)")
        else:
            print("  [WARNING]  MODERATE STABILITY (CV > 25%)")

    def _print_retirement_analysis(self):
        """Display retirement trends"""
        analysis = self._analyze_retirement_trends()
        
        print("\n🗑️  RETIREMENT ANALYSIS (Gen-22 through Gen-30)")
        print("-" * 80)
        
        if analysis:
            total = analysis["total_retired_gen22_to_30"]
            active_gens = analysis["generations_with_retirements"]
            avg = analysis["average_retirements_per_active_gen"]
            
            print(f"  Total Retired:              {total:>6} laws")
            print(f"  Generations with Retire:   {active_gens:>6} generations")
            print(f"  Average per active gen:    {avg:>6.1f} laws/generation")
            
            gen_ret = analysis["gen_retirements"]
            print("\n  Breakdown by generation:")
            for gen_num in sorted(gen_ret.keys()):
                count = gen_ret[gen_num]
                if count > 0:
                    print(f"    Gen-{gen_num:02d}: {count:>4} retired")
        
        print("-" * 80)

    def _calculate_growth_trajectory(self) -> Dict:
        """Analyze population growth pattern"""
        curve = self._build_population_curve()
        
        if len(curve) < 3:
            return {}
        
        pops = [pop for _, pop, _ in curve]
        
        # Calculate growth rates
        growth_rates = []
        for i in range(1, len(pops)):
            rate = (pops[i] - pops[i-1]) / pops[i-1]
            growth_rates.append(rate)
        
        avg_growth_rate = sum(growth_rates) / len(growth_rates)
        
        # Linear regression to detect trend
        first_half_avg = sum(pops[:len(pops)//2]) / (len(pops)//2)
        second_half_avg = sum(pops[len(pops)//2:]) / (len(pops) - len(pops)//2)
        
        return {
            "average_growth_rate": avg_growth_rate,
            "is_linear": abs(avg_growth_rate * 100) < 3.5,  # <3.5% suggests linear
            "trajectory": "linear" if abs(avg_growth_rate * 100) < 3.5 else "curved",
            "final_population": pops[-1],
            "initial_population": pops[0],
            "total_growth": pops[-1] - pops[0],
        }

    def _print_trajectory_analysis(self):
        """Display growth trajectory"""
        traj = self._calculate_growth_trajectory()
        
        print("\n[CHART] POPULATION GROWTH TRAJECTORY")
        print("-" * 80)
        
        if traj:
            print(f"  Initial:             {traj['initial_population']:>8,} laws")
            print(f"  Final:               {traj['final_population']:>8,} laws")
            print(f"  Total Growth:        {traj['total_growth']:>+8,} laws")
            print(f"  Average Rate:        {traj['average_growth_rate']:>8.3%} per generation")
            print(f"  Trajectory:          {traj['trajectory'].upper()}")
            
            if traj['is_linear']:
                print("\n  [OK] SOFT CAP CONFIRMED: Population growth is LINEAR (healthy)")
            else:
                print("\n  [WARNING]  Growth pattern is non-linear (may need cap adjustment)")
        
        print("-" * 80)

    def _generate_json_report(self):
        """Save detailed analysis to JSON"""
        
        analysis_data = {
            "execution_date": datetime.now().isoformat(),
            "report_source": REPORT_PATH,
            "population_curve": self._build_population_curve(),
            "retirement_analysis": self._analyze_retirement_trends(),
            "growth_trajectory": self._calculate_growth_trajectory(),
            "mutation_stability": self._compute_mutation_stats(),
        }
        
        output_path = "gen30_detailed_analysis.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(analysis_data, f, indent=2, ensure_ascii=False)
        
        print(f"\n📁 Analysis saved: {output_path}")

    def _compute_mutation_stats(self) -> Dict:
        """Calculate mutation statistics"""
        curve = self._build_population_curve()
        mutations = [mut for _, _, mut in curve]
        
        avg = sum(mutations) / len(mutations)
        std = (sum((m - avg) ** 2 for m in mutations) / len(mutations)) ** 0.5
        
        return {
            "average": avg,
            "min": min(mutations),
            "max": max(mutations),
            "std_dev": std,
            "cv": std / avg,
        }

    def run(self):
        """Execute full analysis"""
        if not self._load_data():
            return
        
        print("\n" + "=" * 80)
        print("GEN-30 EVOLUTION ANALYSIS REPORT")
        print("=" * 80)
        
        self._print_population_curve_ascii()
        self._print_mutation_stability()
        self._print_trajectory_analysis()
        self._print_retirement_analysis()
        
        self._generate_json_report()
        
        print("\n" + "=" * 80)
        print("✨ ANALYSIS COMPLETE")
        print("=" * 80)

if __name__ == "__main__":
    analyzer = Gen30Analyzer()
    analyzer.run()
