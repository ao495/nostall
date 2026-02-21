"""
Gen-7 Evolution Visualization Engine

Generate publication-quality visualizations of law evolution:
- Law family tree (blood lineage)
- Confidence heatmap across generations
- Mutation rate per generation
- Retirement reason distribution
- Law survival curves
"""

import json
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np
from pathlib import Path
from typing import Dict, List, Any, Tuple
from datetime import datetime
import networkx as nx
from collections import defaultdict, Counter


class Gen7EvolutionVisualizer:
    """
    Visualization engine for law evolution data.
    
    Creates publication-quality charts showing:
    - Population dynamics
    - Confidence trajectories
    - Family trees
    - Mutation and retirement patterns
    """
    
    def __init__(self, law_file: str, evolution_history_file: str, output_dir: str = "nostall_os/state"):
        """Initialize visualizer"""
        self.law_file = Path(law_file)
        self.evolution_history_file = Path(evolution_history_file)
        self.output_dir = Path(output_dir)
        
        self.laws = self._load_laws()
        self.evolution_history = self._load_evolution_history()
        
    def _load_laws(self) -> List[Dict[str, Any]]:
        """Load law data"""
        if not self.law_file.exists():
            return []
        with open(self.law_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get("discovered_laws", [])
    
    def _load_evolution_history(self) -> Dict[str, Any]:
        """Load evolution history"""
        if not self.evolution_history_file.exists():
            return {"generation_timeline": [], "mutation_log": [], "retirement_log": []}
        with open(self.evolution_history_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    # ============================================================
    # Visualization 1: Population Dynamics
    # ============================================================
    
    def plot_population_dynamics(self, filename: str = "evolution_population_dynamics.png"):
        """
        Plot population size across generations.
        Shows: total laws, mutations created, retirements
        """
        generations = self.evolution_history.get("generation_timeline", [])
        if not generations:
            return
        
        gen_nums = [g["generation"] for g in generations]
        laws_after = [g["laws_after"] for g in generations]
        mutations = [g["mutations_created"] for g in generations]
        retired = [g["retired"] for g in generations]
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
        
        # Population size
        ax1.plot(gen_nums, laws_after, marker='o', linewidth=2, markersize=8, color='#2E86AB')
        ax1.fill_between(gen_nums, laws_after, alpha=0.3, color='#2E86AB')
        ax1.set_xlabel('Generation', fontsize=12, fontweight='bold')
        ax1.set_ylabel('Total Laws in Population', fontsize=12, fontweight='bold')
        ax1.set_title('Law Population Growth Across Generations', fontsize=14, fontweight='bold')
        ax1.grid(True, alpha=0.3)
        ax1.set_xticks(gen_nums)
        
        # Mutation and retirement
        x = np.arange(len(gen_nums))
        width = 0.35
        ax2.bar(x - width/2, mutations, width, label='Mutations Created', color='#A23B72', alpha=0.8)
        ax2.bar(x + width/2, retired, width, label='Laws Retired', color='#F18F01', alpha=0.8)
        ax2.set_xlabel('Generation', fontsize=12, fontweight='bold')
        ax2.set_ylabel('Count', fontsize=12, fontweight='bold')
        ax2.set_title('Mutations and Retirements per Generation', fontsize=14, fontweight='bold')
        ax2.set_xticks(x)
        ax2.set_xticklabels([f"Gen {g}" for g in gen_nums])
        ax2.legend(fontsize=11)
        ax2.grid(True, alpha=0.3, axis='y')
        
        plt.tight_layout()
        plt.savefig(self.output_dir / filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        return filename
    
    # ============================================================
    # Visualization 2: Confidence Heatmap
    # ============================================================
    
    def plot_confidence_heatmap(self, filename: str = "evolution_confidence_heatmap.png"):
        """
        Plot confidence distribution across generations.
        Shows evolution of confidence levels.
        """
        generations = self.evolution_history.get("generation_timeline", [])
        if not generations:
            return
        
        confidence_ranges = {
            'Very High (0.9-1.0)': 0,
            'High (0.8-0.9)': 0,
            'Medium (0.6-0.8)': 0,
            'Low (0.4-0.6)': 0,
            'Very Low (0-0.4)': 0
        }
        
        # Count laws by confidence at each generation
        gen_data = []
        for gen in generations:
            gen_num = gen['generation']
            conf_dist = {k: 0 for k in confidence_ranges}
            
            # Count from current law population
            for law in self.laws:
                # Skip retired laws for this generation count
                if law.get("status") == "retired":
                    continue
                
                conf = law.get("confidence", 0.5)
                if conf >= 0.9:
                    conf_dist['Very High (0.9-1.0)'] += 1
                elif conf >= 0.8:
                    conf_dist['High (0.8-0.9)'] += 1
                elif conf >= 0.6:
                    conf_dist['Medium (0.6-0.8)'] += 1
                elif conf >= 0.4:
                    conf_dist['Low (0.4-0.6)'] += 1
                else:
                    conf_dist['Very Low (0-0.4)'] += 1
            
            gen_data.append(conf_dist)
        
        # Create stacked bar chart
        fig, ax = plt.subplots(figsize=(12, 6))
        
        gen_nums = [g['generation'] for g in generations]
        categories = list(confidence_ranges.keys())
        colors = ['#06D6A0', '#118AB2', '#073B4C', '#EF476F', '#FFD166']
        
        bottom = np.zeros(len(gen_nums))
        
        for i, category in enumerate(categories):
            values = [gen_data[j].get(category, 0) for j in range(len(gen_data))]
            ax.bar(gen_nums, values, label=category, color=colors[i], bottom=bottom)
            bottom += np.array(values)
        
        ax.set_xlabel('Generation', fontsize=12, fontweight='bold')
        ax.set_ylabel('Number of Laws', fontsize=12, fontweight='bold')
        ax.set_title('Confidence Distribution Evolution', fontsize=14, fontweight='bold')
        ax.legend(loc='upper left', fontsize=10)
        ax.grid(True, alpha=0.3, axis='y')
        ax.set_xticks(gen_nums)
        
        plt.tight_layout()
        plt.savefig(self.output_dir / filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        return filename
    
    # ============================================================
    # Visualization 3: Mutation Rate Trend
    # ============================================================
    
    def plot_mutation_rate_trend(self, filename: str = "evolution_mutation_rate.png"):
        """
        Plot mutation rate and success rate across generations.
        """
        generations = self.evolution_history.get("generation_timeline", [])
        if not generations:
            return
        
        gen_nums = [g["generation"] for g in generations]
        mutations = [g["mutations_created"] for g in generations]
        
        # Calculate mutation rate (mutations / parent population)
        mutation_rates = []
        for i, g in enumerate(generations):
            if i == 0:
                mutation_rate = g["mutations_created"] / max(g["laws_before"], 1)
            else:
                mutation_rate = g["mutations_created"] / max(generations[i-1]["laws_after"], 1)
            mutation_rates.append(mutation_rate * 100)  # as percentage
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        ax.plot(gen_nums, mutation_rates, marker='o', linewidth=2.5, markersize=10, 
                color='#A23B72', label='Mutation Rate (%)')
        ax.fill_between(gen_nums, mutation_rates, alpha=0.2, color='#A23B72')
        
        ax.set_xlabel('Generation', fontsize=12, fontweight='bold')
        ax.set_ylabel('Mutation Rate (%)', fontsize=12, fontweight='bold')
        ax.set_title('Mutation Rate Across Generations', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.set_xticks(gen_nums)
        ax.legend(fontsize=11)
        
        # Add value labels
        for i, v in enumerate(mutation_rates):
            ax.text(gen_nums[i], v + 1, f'{v:.1f}%', ha='center', fontsize=9)
        
        plt.tight_layout()
        plt.savefig(self.output_dir / filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        return filename
    
    # ============================================================
    # Visualization 4: Retirement Reasons
    # ============================================================
    
    def plot_retirement_distribution(self, filename: str = "evolution_retirement_reasons.png"):
        """
        Plot distribution of retirement reasons.
        """
        retirement_log = self.evolution_history.get("retirement_log", [])
        if not retirement_log:
            # Create empty chart
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.text(0.5, 0.5, 'No Retirements Yet\n(Awaiting Low-Success Laws)',
                   ha='center', va='center', fontsize=14, transform=ax.transAxes)
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.axis('off')
            plt.savefig(self.output_dir / filename, dpi=300, bbox_inches='tight')
            plt.close()
            return filename
        
        # Extract retirement reasons
        reasons = Counter()
        for entry in retirement_log:
            reason = entry.get("reason", "Unknown")
            # Shorten reason for display
            if "success_rate" in reason:
                reasons["Low Success Rate"] += 1
            elif "confidence" in reason:
                reasons["Low Confidence"] += 1
            elif "never" in reason.lower():
                reasons["Never Applied"] += 1
            else:
                reasons[reason[:30]] += 1
        
        fig, ax = plt.subplots(figsize=(10, 6))
        
        reasons_list = list(reasons.keys())
        counts = list(reasons.values())
        colors = plt.cm.Set3(np.linspace(0, 1, len(reasons_list)))
        
        wedges, texts, autotexts = ax.pie(counts, labels=reasons_list, autopct='%1.1f%%',
                                           colors=colors, startangle=90, textprops={'fontsize': 11})
        
        ax.set_title('Distribution of Law Retirements', fontsize=14, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig(self.output_dir / filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        return filename
    
    # ============================================================
    # Visualization 5: Law Family Tree (Top 10 performers)
    # ============================================================
    
    def plot_family_tree(self, filename: str = "evolution_family_tree.png"):
        """
        Plot law family tree showing parent-child relationships.
        Shows top 10 high-confidence laws and their mutations.
        """
        # Build family tree
        G = nx.DiGraph()
        
        # Get top laws by confidence
        sorted_laws = sorted(self.laws, key=lambda x: x.get("confidence", 0), reverse=True)[:10]
        
        # Add nodes and edges
        for law in sorted_laws:
            law_id = law.get("law_id")
            confidence = law.get("confidence", 0)
            
            # Add node with confidence as attribute
            G.add_node(law_id, confidence=confidence, generation=law.get("generation", "F0"))
            
            # Add children (mutations)
            for other_law in self.laws:
                if other_law.get("parent_id") == law_id:
                    child_id = other_law.get("law_id")
                    child_conf = other_law.get("confidence", 0)
                    G.add_node(child_id, confidence=child_conf, generation=other_law.get("generation", "F1"))
                    G.add_edge(law_id, child_id)
        
        if G.number_of_nodes() == 0:
            return None
        
        # Layout
        pos = nx.spring_layout(G, k=2, iterations=50, seed=42)
        
        fig, ax = plt.subplots(figsize=(14, 10))
        
        # Draw nodes
        node_colors = []
        node_sizes = []
        for node in G.nodes():
            conf = G.nodes[node].get("confidence", 0.5)
            node_colors.append(conf)
            node_sizes.append(1500 + conf * 2000)
        
        nodes = nx.draw_networkx_nodes(G, pos, node_color=node_colors, node_size=node_sizes,
                                       cmap='YlGn', ax=ax, vmin=0, vmax=1)
        
        # Draw edges
        nx.draw_networkx_edges(G, pos, edge_color='gray', arrows=True, 
                              arrowsize=20, arrowstyle='->', ax=ax, alpha=0.6)
        
        # Draw labels (shortened)
        labels = {node: node.split('_')[0][:10] for node in G.nodes()}
        nx.draw_networkx_labels(G, pos, labels, font_size=8, font_weight='bold', ax=ax)
        
        ax.set_title('Law Family Tree (Top 10 Performers + Children)', fontsize=14, fontweight='bold')
        ax.axis('off')
        
        # Add colorbar
        sm = plt.cm.ScalarMappable(cmap='YlGn', norm=plt.Normalize(vmin=0, vmax=1))
        sm.set_array([])
        cbar = plt.colorbar(sm, ax=ax, fraction=0.046, pad=0.04)
        cbar.set_label('Confidence', fontsize=11)
        
        plt.tight_layout()
        plt.savefig(self.output_dir / filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        return filename
    
    # ============================================================
    # Visualization 6: Confidence Evolution by Law Type
    # ============================================================
    
    def plot_confidence_by_type(self, filename: str = "evolution_confidence_by_type.png"):
        """
        Plot average confidence by law type over generations.
        """
        law_types = defaultdict(lambda: defaultdict(list))
        
        for law in self.laws:
            if law.get("status") == "retired":
                continue
            
            law_type = law.get("type", "unknown")
            generation = law.get("generation", "F0")
            confidence = law.get("confidence", 0.5)
            
            law_types[law_type][generation].append(confidence)
        
        if not law_types:
            return None
        
        fig, ax = plt.subplots(figsize=(12, 6))
        
        generations_order = ["F0", "F1", "F2", "F3", "F4"]
        
        for law_type in law_types.keys():
            avg_confs = []
            gens_present = []
            
            for gen in generations_order:
                if gen in law_types[law_type]:
                    avg_conf = np.mean(law_types[law_type][gen])
                    avg_confs.append(avg_conf)
                    gens_present.append(gen)
            
            if avg_confs:
                ax.plot(gens_present, avg_confs, marker='o', label=law_type[:30], linewidth=2, markersize=8)
        
        ax.set_xlabel('Generation', fontsize=12, fontweight='bold')
        ax.set_ylabel('Average Confidence', fontsize=12, fontweight='bold')
        ax.set_title('Confidence Evolution by Law Type', fontsize=14, fontweight='bold')
        ax.legend(fontsize=10, loc='best')
        ax.grid(True, alpha=0.3)
        ax.set_ylim(0, 1)
        
        plt.tight_layout()
        plt.savefig(self.output_dir / filename, dpi=300, bbox_inches='tight')
        plt.close()
        
        return filename
    
    # ============================================================
    # Generate All Visualizations
    # ============================================================
    
    def generate_all(self) -> Dict[str, str]:
        """Generate all visualizations"""
        results = {}
        
        print("[Visualizer] Generating population dynamics...")
        results['population'] = self.plot_population_dynamics()
        
        print("[Visualizer] Generating confidence heatmap...")
        results['confidence'] = self.plot_confidence_heatmap()
        
        print("[Visualizer] Generating mutation rate trend...")
        results['mutation_rate'] = self.plot_mutation_rate_trend()
        
        print("[Visualizer] Generating retirement distribution...")
        results['retirement'] = self.plot_retirement_distribution()
        
        print("[Visualizer] Generating family tree...")
        ft = self.plot_family_tree()
        if ft:
            results['family_tree'] = ft
        
        print("[Visualizer] Generating confidence by type...")
        cbt = self.plot_confidence_by_type()
        if cbt:
            results['confidence_by_type'] = cbt
        
        return results


# ============================================================
# Main Entry Point
# ============================================================

def main():
    """Generate all visualizations"""
    
    visualizer = Gen7EvolutionVisualizer(
        law_file="nostall_os/state/law.json",
        evolution_history_file="nostall_os/state/law_evolution_history.json"
    )
    
    print("\n" + "="*60)
    print("[Gen-7 Evolution Visualizer]")
    print("="*60)
    
    results = visualizer.generate_all()
    
    print("\n[Generated Visualizations]")
    for name, filename in results.items():
        if filename:
            print(f"  ✓ {name}: {filename}")
    
    print("\n" + "="*60)
    print("[Visualization Generation Complete]")
    print("="*60 + "\n")
    
    return results


if __name__ == "__main__":
    main()
