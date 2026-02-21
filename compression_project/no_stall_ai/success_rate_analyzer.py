#!/usr/bin/env python
"""
Success Rate Analysis & Family Tree Visualization

This script:
1. Analyzes which laws have the highest success_rate
2. Creates family lineage tracking (parent→child success correlation)
3. Exports success metrics by law type
4. Identifies "winning" mutation families
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple
from collections import defaultdict
import statistics

class SuccessRateAnalyzer:
    """Analyze law application success rates and family lineages"""
    
    def __init__(self, 
                 law_file: str = "nostall_os/state/law.json",
                 tracker_file: str = "nostall_os/state/law_application_tracker.json",
                 evo_history_file: str = "nostall_os/state/law_evolution_history.json"):
        
        self.law_file = Path(law_file)
        self.tracker_file = Path(tracker_file)
        self.evo_history_file = Path(evo_history_file)
        
        self.laws = self._load_laws()
        self.tracker = self._load_tracker()
        self.evo_history = self._load_evo_history()
        
    def _load_laws(self) -> List[Dict]:
        """Load law registry"""
        if not self.law_file.exists():
            return []
        with open(self.law_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data.get("discovered_laws", [])
    
    def _load_tracker(self) -> Dict:
        """Load law application tracker"""
        if not self.tracker_file.exists():
            return {}
        with open(self.tracker_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _load_evo_history(self) -> Dict:
        """Load evolution history"""
        if not self.evo_history_file.exists():
            return {"generation_timeline": [], "mutation_log": []}
        with open(self.evo_history_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    # ========================================================
    # Analysis Methods
    # ========================================================
    
    def get_success_rankings(self) -> List[Tuple[str, float]]:
        """Get laws ranked by success_rate"""
        rankings = []
        for law in self.laws:
            law_id = law.get("law_id")
            tracker_entry = self.tracker.get(law_id, {})
            apps = tracker_entry.get("application_count", 0)
            
            if apps == 0:
                success_rate = 0.0
            else:
                successes = tracker_entry.get("success_count", 0)
                success_rate = successes / max(apps, 1)
            
            rankings.append((law_id, success_rate, apps, law.get("name", "?")))
        
        # Sort by success_rate descending
        rankings.sort(key=lambda x: x[1], reverse=True)
        return rankings
    
    def get_family_tree_success(self) -> Dict[str, Dict]:
        """Analyze success by family lineage"""
        families = defaultdict(lambda: {"laws": [], "avg_success": 0.0, "count": 0})
        
        mutation_log = self.evo_history.get("mutation_log", [])
        parent_to_children = defaultdict(list)
        
        # Build parent→child map
        for mutation in mutation_log:
            parent = mutation.get("parent_id")
            child = mutation.get("child_id")
            parent_to_children[parent].append(child)
        
        # Calculate family success
        for law in self.laws:
            law_id = law.get("law_id")
            parent_id = law.get("parent_id", law_id)  # Use self if no parent
            
            tracker_entry = self.tracker.get(law_id, {})
            apps = tracker_entry.get("application_count", 0)
            if apps > 0:
                success_rate = tracker_entry.get("success_count", 0) / apps
            else:
                success_rate = 0.0
            
            families[parent_id]["laws"].append({
                "id": law_id,
                "success_rate": success_rate,
                "applications": apps,
                "generation": law.get("generation", "unknown")
            })
        
        # Calculate averages
        for family_id, family_data in families.items():
            if family_data["laws"]:
                success_rates = [l["success_rate"] for l in family_data["laws"] if l["success_rate"] > 0]
                if success_rates:
                    family_data["avg_success"] = statistics.mean(success_rates)
                family_data["count"] = len(family_data["laws"])
        
        return dict(families)
    
    def get_type_success_distribution(self) -> Dict[str, Dict]:
        """Analyze success by law type"""
        type_stats = defaultdict(lambda: {"total": 0, "success_count": 0, "success_rate": 0.0})
        
        for law in self.laws:
            law_type = law.get("type", "unknown")
            tracker_entry = self.tracker.get(law.get("law_id"), {})
            
            apps = tracker_entry.get("application_count", 0)
            succs = tracker_entry.get("success_count", 0)
            
            type_stats[law_type]["total"] += apps
            type_stats[law_type]["success_count"] += succs
        
        # Calculate rates
        for law_type, stats in type_stats.items():
            if stats["total"] > 0:
                stats["success_rate"] = stats["success_count"] / stats["total"]
        
        return dict(type_stats)
    
    def export_success_report(self, filename: str = "success_analysis_report.md") -> str:
        """Export comprehensive success analysis report"""
        
        report = "# Success Rate Analysis Report\n\n"
        report += f"**Generated:** {Path.cwd().name}\n"
        report += f"**Total Laws:** {len(self.laws)}\n"
        report += f"**Active Generations:** {len(self.evo_history.get('generation_timeline', []))}\n\n"
        
        # Top performers
        report += "## Top 10 Performers (by Success Rate)\n\n"
        rankings = self.get_success_rankings()
        for i, (law_id, rate, apps, name) in enumerate(rankings[:10], 1):
            if apps > 0:
                report += f"{i}. **{name}** ({law_id})\n"
                report += f"   - Success Rate: {rate*100:.1f}% ({rate:.3f})\n"
                report += f"   - Applications: {apps}\n\n"
        
        # Family tree analysis
        report += "## Success by Family Lineage\n\n"
        families = self.get_family_tree_success()
        top_families = sorted(
            families.items(),
            key=lambda x: x[1].get("avg_success", 0),
            reverse=True
        )[:5]
        
        for parent_id, family_data in top_families:
            report += f"### Family: {parent_id[:20]}...\n"
            report += f"- Members: {family_data['count']}\n"
            report += f"- Avg Success: {family_data['avg_success']*100:.1f}%\n"
            report += f"- Laws: {', '.join([l['id'][:15]+'...' for l in family_data['laws'][:3]])}\n\n"
        
        # Type analysis
        report += "## Success by Law Type\n\n"
        type_success = self.get_type_success_distribution()
        for law_type in sorted(type_success.keys()):
            stats = type_success[law_type]
            report += f"- **{law_type}**: {stats['success_rate']*100:.1f}% ({stats['success_count']}/{stats['total']})\n"
        
        # Export
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(report)
        
        return filename
    
    def export_family_tree_json(self, filename: str = "family_tree_success.json") -> str:
        """Export family tree data as JSON for visualization"""
        families = self.get_family_tree_success()
        
        output = {
            "timestamp": Path.cwd().name,
            "total_families": len(families),
            "families": families,
            "summary": {
                "total_laws": len(self.laws),
                "total_applications": sum(self.tracker.get(l["law_id"], {}).get("application_count", 0) for l in self.laws),
                "total_successes": sum(self.tracker.get(l["law_id"], {}).get("success_count", 0) for l in self.laws),
            }
        }
        
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        
        return filename


# ========================================================
# Main
# ========================================================

def main():
    analyzer = SuccessRateAnalyzer()
    
    print("\n" + "=" * 60)
    print("[Success Rate Analyzer]")
    print("=" * 60)
    
    # Export reports
    report_file = analyzer.export_success_report("success_analysis_report.md")
    print(f"✓ Exported: {report_file}")
    
    tree_file = analyzer.export_family_tree_json("family_tree_success.json")
    print(f"✓ Exported: {tree_file}")
    
    # Print top performers
    rankings = analyzer.get_success_rankings()
    print("\n[Top 5 Performers]")
    for i, (law_id, rate, apps, name) in enumerate(rankings[:5], 1):
        if apps > 0:
            print(f"{i}. {name}: {rate*100:.1f}% ({apps} apps)")
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
