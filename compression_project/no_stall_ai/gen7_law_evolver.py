"""
Gen-7 Law Evolution Engine

The civilization's meta-evolution layer: Laws learn from their success rates
and generate new variants (mutations) while retiring unsuccessful ones.

This is where laws themselves evolve.
"""

import json
import random
import uuid
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple


class Gen7LawEvolver:
    """
    Law Evolution Engine
    
    Responsibility:
    - Update law confidence based on real success rates
    - Generate F1 mutations from high-performing laws
    - Retire consistently failing laws
    - Track evolution timeline
    - Enable generational advancement
    """
    
    def __init__(self, law_file: str, tracker_file: str, output_dir: str = "nostall_os/state"):
        """
        Initialize Gen-7 Law Evolver
        
        Args:
            law_file: Path to law.json
            tracker_file: Path to law_application_tracker.json
            output_dir: Directory for outputs
        """
        self.law_file = Path(law_file)
        self.tracker_file = Path(tracker_file)
        self.output_dir = Path(output_dir)
        self.evolution_history_file = self.output_dir / "law_evolution_history.json"
        
        self.laws = self._load_laws()
        self.tracker = self._load_tracker()
        self.evolution_history = self._load_evolution_history()
        self.current_generation = self._get_current_generation()
        
        # === CRITICAL: Initialize tracking fields on all laws ===
        # Ensure every law has success_count, failure_count, recent_success_cycles
        self._initialize_law_tracking_fields()
        
    # ============================================================
    # Initialization & Cleanup
    # ============================================================
    
    def _initialize_law_tracking_fields(self) -> None:
        """Initialize success/failure tracking on all laws from tracker data."""
        success_counts = self.tracker.get('success_counts', {})
        total_counts = self.tracker.get('total_counts', {})
        
        for law in self.laws:
            law_id = law.get('law_id')
            
            if "success_count" not in law:
                # Get actual success count from tracker
                law["success_count"] = success_counts.get(law_id, 0)
            
            if "failure_count" not in law:
                # Calculate failure count: total - success
                total = total_counts.get(law_id, 0)
                success = success_counts.get(law_id, 0)
                law["failure_count"] = max(0, total - success)
            
            if "recent_success_cycles" not in law:
                law["recent_success_cycles"] = []
        
    # ============================================================
    # Loading & Persistence
    # ============================================================
    
    def _load_laws(self) -> List[Dict[str, Any]]:
        """Load discovered laws from law.json"""
        if not self.law_file.exists():
            return []
        
        with open(self.law_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get("discovered_laws", [])
    
    def _load_tracker(self) -> Dict[str, Any]:
        """Load law application tracker"""
        if not self.tracker_file.exists():
            return {
                "tracker_type": "law_application_success",
                "total_applications": 0,
                "success_counts": {},
                "total_counts": {},
                "success_rates": {},
                "application_log": []
            }
        
        with open(self.tracker_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _load_evolution_history(self) -> Dict[str, Any]:
        """Load or initialize evolution history"""
        if not self.evolution_history_file.exists():
            return {
                "evolution_type": "law_generational_evolution",
                "generation_timeline": [],
                "mutation_log": [],
                "retirement_log": [],
                "first_evolution": datetime.now().isoformat(),
                "last_evolution": None,
                "total_generations": 0
            }
        
        with open(self.evolution_history_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _get_current_generation(self) -> int:
        """Get current generation number"""
        return len(self.evolution_history["generation_timeline"])
    
    def _save_laws(self):
        """Persist updated laws to law.json"""
        # Recalculate stats
        avg_confidence = sum(l.get("confidence", 0) for l in self.laws) / max(len(self.laws), 1)
        
        output = {
            "discovered_laws": self.laws,
            "total_laws": len(self.laws),
            "average_confidence": avg_confidence,
            "last_updated": datetime.now().isoformat()
        }
        
        with open(self.law_file, 'w', encoding='utf-8') as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
    
    def _save_evolution_history(self):
        """Persist evolution history"""
        self.evolution_history["last_evolution"] = datetime.now().isoformat()
        self.evolution_history["total_generations"] = len(self.evolution_history["generation_timeline"])
        
        with open(self.evolution_history_file, 'w', encoding='utf-8') as f:
            json.dump(self.evolution_history, f, ensure_ascii=False, indent=2)
    
    # ============================================================
    # Core Evolution Logic
    # ============================================================
    
    def get_success_rate(self, law_id: str) -> float:
        """Get success rate for a law from tracker"""
        success_rates = self.tracker.get("success_rates", {})
        return success_rates.get(law_id, 0.0)
    
    def get_total_applications(self, law_id: str) -> int:
        """Get total applications count for a law"""
        total_counts = self.tracker.get("total_counts", {})
        return total_counts.get(law_id, 0)
    
    def update_confidence(self, law_id: str, success_rate: float) -> Tuple[float, float]:
        """
        Update law confidence based on Bayesian update.
        
        Formula: new_confidence = old_confidence * 0.7 + success_rate * 0.3
        
        Also tracks success/failure counts for retirement decisions.
        
        This gives:
        - 70% weight to historical confidence (respect the past)
        - 30% weight to new empirical data (adapt to reality)
        
        Args:
            law_id: Law identifier
            success_rate: Empirical success rate (0.0-1.0)
        
        Returns:
            Tuple[old_confidence, new_confidence]
        """
        law = self._get_law(law_id)
        if not law:
            return 0.0, 0.0
        
        # Initialize tracking fields if missing
        if "success_count" not in law:
            law["success_count"] = 0
        if "failure_count" not in law:
            law["failure_count"] = 0
        if "recent_success_cycles" not in law:
            law["recent_success_cycles"] = []
        
        old_confidence = law.get("confidence", 0.5)
        
        # Update success/failure counts based on success_rate
        # If success_rate >= 0.5, count as success; else as failure
        if success_rate >= 0.5:
            law["success_count"] += 1
            law["recent_success_cycles"].append(1)
        else:
            law["failure_count"] += 1
            law["recent_success_cycles"].append(0)
        
        # Keep only recent 10 cycles for memory
        if len(law["recent_success_cycles"]) > 10:
            law["recent_success_cycles"] = law["recent_success_cycles"][-10:]
        
        # Bayesian confidence update
        new_confidence = (old_confidence * 0.7) + (success_rate * 0.3)
        
        # Clamp to [0, 1]
        new_confidence = max(0.0, min(1.0, new_confidence))
        
        law["confidence"] = new_confidence
        
        return old_confidence, new_confidence
    
    def generate_mutation(self, parent_law_id: str) -> Optional[Dict[str, Any]]:
        """
        Generate F1 mutation from a successful parent law.
        
        Mutations include:
        - Slight threshold adjustments (+-5-10%)
        - Effect refinement
        - Reduced initial confidence (85% of parent)
        - Generation tag for tracking
        
        Args:
            parent_law_id: Parent law identifier
        
        Returns:
            New mutation law dict or None if parent not found
        """
        parent = self._get_law(parent_law_id)
        if not parent:
            return None
        
        # Create child copy
        child = {
            k: v for k, v in parent.items()
            if k not in ["law_id", "generation", "parent_id", "discovered_at"]
        }
        
        # New identity
        child_id = f"{parent_law_id}_F1_var_{str(uuid.uuid4())[:8]}"
        child["law_id"] = child_id
        
        # Mark as F1 variant
        child["generation"] = "F1"
        child["parent_id"] = parent_law_id
        child["discovered_at"] = datetime.now().isoformat()
        
        # Reduce confidence (humble start)
        child["confidence"] = parent.get("confidence", 0.5) * 0.85
        
        # === CRITICAL: Initialize tracking for new mutation ===
        # New laws start with no applications
        child["success_count"] = 0
        child["failure_count"] = 0
        child["recent_success_cycles"] = []
        
        # Apply subtle mutations to conditions
        if "conditions" in child and isinstance(child["conditions"], dict):
            for key, value in child["conditions"].items():
                if isinstance(value, (int, float)):
                    # +/- 10% adjustment
                    mutation_factor = 0.9 + random.random() * 0.2  # 0.9 to 1.1
                    child["conditions"][key] = value * mutation_factor
        
        # Mark mutation attempt
        self.evolution_history["mutation_log"].append({
            "timestamp": datetime.now().isoformat(),
            "parent_id": parent_law_id,
            "child_id": child_id,
            "parent_confidence": parent.get("confidence", 0.5),
            "child_confidence": child["confidence"],
            "status": "created"
        })
        
        return child
    
    def should_retire(self, law_id: str) -> Tuple[bool, str]:
        """
        Determine if a law should be retired from the gene pool.
        
        === GOLDEN 3-CONDITION RETIREMENT RULES ===
        Condition 1: confidence < 0.45 → retire (basic threshold)
        Condition 2: recent 3 cycles success = 0 → retire (short-term extinction)
        Condition 3: success_count < failure_count * 0.5 → retire (distribution balance)
        
        These 3 rules together:
        - STOP exponential expansion
        - ENABLE natural selection
        - KILL weak mutations early
        - PRESERVE strong laws for breeding
        
        EXCEPTION: New laws (never applied) are not retired until they've been tried
        
        Args:
            law_id: Law identifier
        
        Returns:
            Tuple[should_retire, reason]
        """
        law = self._get_law(law_id)
        
        if not law:
            return False, ""
        
        confidence = law.get("confidence", 0.5)
        
        # === USE TRACKER DATA FOR SUCCESS/FAILURE COUNTS (source of truth) ===
        # Tracker is always up-to-date; law pool may be stale
        success_counts = self.tracker.get('success_counts', {})
        total_counts = self.tracker.get('total_counts', {})
        
        success_count = success_counts.get(law_id, 0)
        total_count = total_counts.get(law_id, 0)
        failure_count = max(0, total_count - success_count)
        
        recent_success_cycles = law.get("recent_success_cycles", [])
        
        # === EXCEPTION: Protect new laws that haven't been tried yet ===
        # If a law has never been applied, don't retire it yet
        if total_count == 0:
            # New law - give it a chance to be tried
            return False, ""
        
        # === CONDITION 1: confidence < 0.45 ===
        # Basic threshold for viability
        if confidence < 0.45:
            return True, f"Low confidence ({confidence:.3f} < 0.45)"
        
        # === CONDITION 2: recent 3 cycles success = 0 ===
        # Short-term extinction condition: 3 consecutive failures mean environmental mismatch
        if len(recent_success_cycles) >= 3:
            recent_results = recent_success_cycles[-3:]
            if sum(recent_results) == 0:
                return True, f"Failed all recent 3 cycles (environment mismatch)"
        
        # === CONDITION 3: success_count < failure_count * 0.5 ===
        # Distribution balance: failures must not dominate too heavily
        if failure_count > 0 and success_count < (failure_count * 0.5):
            return True, f"Distribution imbalance: {success_count} successes vs {failure_count} failures"
        
        return False, ""
    
    # ============================================================
    # Utility Methods
    # ============================================================
    
    def _get_law(self, law_id: str) -> Optional[Dict[str, Any]]:
        """Find law by ID"""
        for law in self.laws:
            if law.get("law_id") == law_id:
                return law
        return None
    
    def get_high_performers(self, threshold: float = 0.70) -> List[Dict[str, Any]]:
        """Get laws with confidence >= threshold"""
        return [l for l in self.laws if l.get("confidence", 0) >= threshold]
    
    def calculate_fitness(self, law: Dict[str, Any]) -> float:
        """
        Calculate law fitness score.
        
        fitness = confidence * success_rate
        
        This combines:
        - Historical confidence (domain knowledge)
        - Empirical success rate (actual performance)
        """
        law_id = law.get("law_id")
        confidence = law.get("confidence", 0.5)
        success_rate = self.get_success_rate(law_id)
        
        return confidence * success_rate
    
    # ============================================================
    # Evolution Execution
    # ============================================================
    
    def evolve_generation(self) -> Dict[str, Any]:
        """
        Execute one generation of law evolution.
        
        Steps:
        1. Re-sync law pool with latest tracker data (critical!)
        2. Update all law confidences based on success rates
        3. Generate mutations from high-performers
        4. Retire low-performers
        5. Persist results
        6. Record statistics
        
        Returns:
            Dictionary with evolution statistics
        """
        # === CRITICAL: Re-sync law pool with latest tracker data ===
        # Tracker may have been updated since __init__, so reload it
        self.tracker = self._load_tracker()
        self._initialize_law_tracking_fields()
        
        generation_num = self.current_generation
        laws_before = len(self.laws)
        mutations_created = []
        retired_laws = []
        confidence_updates = []
        
        # Step 1: Update confidence for all laws with tracked success rates
        for law in self.laws:
            law_id = law.get("law_id")
            success_rate = self.get_success_rate(law_id)
            
            if success_rate > 0:  # Only update if we have data
                old_conf, new_conf = self.update_confidence(law_id, success_rate)
                confidence_updates.append({
                    "law_id": law_id,
                    "old_confidence": old_conf,
                    "new_confidence": new_conf,
                    "success_rate": success_rate,
                    "change": new_conf - old_conf
                })
        
        # Step 2: Generate mutations from high-performers
        # === SOFT CAP: Dynamically adjust mutation rate based on population ===
        current_population = len(self.laws)
        
        # Import constants from nostall_parallel_runner
        try:
            from nostall_parallel_runner import POPULATION_CAP, MIN_MUTATION_RATE
        except ImportError:
            POPULATION_CAP = 1800
            MIN_MUTATION_RATE = 0.15
        
        # Calculate cap factor: linear decay from 1.0 to MIN_MUTATION_RATE
        if current_population > POPULATION_CAP:
            # Reduce mutation rate as population exceeds cap
            cap_factor = max(
                MIN_MUTATION_RATE,
                1.0 - ((current_population - POPULATION_CAP) / POPULATION_CAP)
            )
        else:
            cap_factor = 1.0
        
        # Apply cap factor to base mutation rate (0.5 = 50%)
        base_mutation_rate = 0.5
        adjusted_mutation_rate = base_mutation_rate * cap_factor
        
        # Track cap statistics
        cap_stats = {
            "current_population": current_population,
            "population_cap": POPULATION_CAP,
            "cap_factor": round(cap_factor, 4),
            "base_mutation_rate": base_mutation_rate,
            "adjusted_mutation_rate": round(adjusted_mutation_rate, 4)
        }
        
        high_performers = self.get_high_performers(threshold=0.70)
        for law in high_performers:
            # Use adjusted mutation rate instead of fixed 0.5
            if random.random() < adjusted_mutation_rate:
                mutation = self.generate_mutation(law.get("law_id"))
                if mutation:
                    self.laws.append(mutation)
                    mutations_created.append({
                        "parent_id": law.get("law_id"),
                        "child_id": mutation.get("law_id"),
                        "parent_confidence": law.get("confidence"),
                        "child_confidence": mutation.get("confidence")
                    })
        
        # Step 3: Retire low-performers
        for law in self.laws[:]:  # Copy list to avoid modification during iteration
            law_id = law.get("law_id")
            should_ret, reason = self.should_retire(law_id)
            
            if should_ret:
                law["status"] = "retired"
                law["retired_at"] = datetime.now().isoformat()
                law["retirement_reason"] = reason
                retired_laws.append({
                    "law_id": law_id,
                    "reason": reason,
                    "final_confidence": law.get("confidence")
                })
                
                self.evolution_history["retirement_log"].append({
                    "timestamp": datetime.now().isoformat(),
                    "law_id": law_id,
                    "reason": reason,
                    "generation": generation_num
                })
        
        # === CRITICAL FIX: Actually remove retired laws from pool ===
        # Without this, retired laws remain in memory and consume resources
        self.laws = [l for l in self.laws if l.get("status") != "retired"]
        
        # Step 4: Calculate generation statistics
        avg_confidence_before = sum(
            l.get("confidence", 0) for l in self.laws if l.get("status") != "retired"
        ) / max(len([l for l in self.laws if l.get("status") != "retired"]), 1)
        
        active_laws = [l for l in self.laws if l.get("status") != "retired"]
        avg_confidence_after = sum(
            l.get("confidence", 0) for l in active_laws
        ) / max(len(active_laws), 1)
        
        # Step 5: Record timeline
        generation_record = {
            "generation": generation_num,
            "timestamp": datetime.now().isoformat(),
            "laws_before": laws_before,
            "laws_after": len(self.laws),
            "mutations_created": len(mutations_created),
            "retired": len(retired_laws),
            "avg_confidence_before": avg_confidence_before,
            "avg_confidence_after": avg_confidence_after,
            "confidence_delta": avg_confidence_after - avg_confidence_before,
            "high_performers": len(high_performers),
            "top_laws": self._get_top_laws(n=3),
            "population_control": cap_stats  # Track soft cap statistics
        }
        
        self.evolution_history["generation_timeline"].append(generation_record)
        
        # Step 6: Persist all changes
        self._save_laws()
        self._save_evolution_history()
        
        # Return summary
        return {
            "generation": generation_num,
            "success": True,
            "laws_before": laws_before,
            "laws_after": len(self.laws),
            "mutations_created": len(mutations_created),
            "retired": len(retired_laws),
            "retired_laws": retired_laws,  # Add full retirement details for audit
            "confidence_updates": len(confidence_updates),
            "avg_confidence_shift": avg_confidence_after - avg_confidence_before,
            "active_laws": len(active_laws),
            "statistics": generation_record
        }
    
    def _get_top_laws(self, n: int = 3) -> List[Dict[str, Any]]:
        """Get top N laws by fitness score"""
        scored_laws = [
            {
                "law_id": l.get("law_id"),
                "name": l.get("name"),
                "confidence": l.get("confidence"),
                "success_rate": self.get_success_rate(l.get("law_id")),
                "fitness": self.calculate_fitness(l)
            }
            for l in self.laws
            if l.get("status") != "retired"
        ]
        
        return sorted(scored_laws, key=lambda x: x["fitness"], reverse=True)[:n]
    
    # ============================================================
    # Reporting
    # ============================================================
    
    def export_evolution_report(self) -> str:
        """
        Generate human-readable evolution report.
        
        Returns:
            Markdown formatted report
        """
        report = []
        report.append("# Law Evolution Report\n")
        report.append(f"**Generated:** {datetime.now().isoformat()}\n")
        report.append(f"**Current Generation:** {self.current_generation}\n")
        
        # Timeline summary
        report.append("\n## Evolution Timeline\n")
        for gen_record in self.evolution_history["generation_timeline"][-3:]:  # Last 3 generations
            gen = gen_record["generation"]
            report.append(f"\n### Generation {gen}\n")
            report.append(f"- Timestamp: {gen_record['timestamp']}\n")
            report.append(f"- Laws: {gen_record['laws_before']} → {gen_record['laws_after']}\n")
            report.append(f"- Mutations: {gen_record['mutations_created']}\n")
            report.append(f"- Retired: {gen_record['retired']}\n")
            report.append(f"- Confidence: {gen_record['avg_confidence_before']:.3f} → {gen_record['avg_confidence_after']:.3f}\n")
        
        # Top performers
        report.append("\n## Current Top Laws\n")
        top_laws = self._get_top_laws(n=5)
        for i, law in enumerate(top_laws, 1):
            report.append(f"\n{i}. **{law['law_id']}**\n")
            report.append(f"   - Name: {law['name']}\n")
            report.append(f"   - Confidence: {law['confidence']:.3f}\n")
            report.append(f"   - Success Rate: {law['success_rate']:.1%}\n")
            report.append(f"   - Fitness: {law['fitness']:.3f}\n")
        
        # Statistics
        total_laws = len(self.laws)
        active_laws = len([l for l in self.laws if l.get("status") != "retired"])
        retired_laws = len([l for l in self.laws if l.get("status") == "retired"])
        
        report.append("\n## Statistics\n")
        report.append(f"- Total Laws (including retired): {total_laws}\n")
        report.append(f"- Active Laws: {active_laws}\n")
        report.append(f"- Retired Laws: {retired_laws}\n")
        report.append(f"- Total Mutations Generated: {len(self.evolution_history['mutation_log'])}\n")
        report.append(f"- Total Retirements: {len(self.evolution_history['retirement_log'])}\n")
        
        return "\n".join(report)
    
    def save_evolution_report(self, filename: str = "law_evolution_report.md"):
        """Save evolution report to file"""
        report_path = self.output_dir / filename
        report_content = self.export_evolution_report()
        
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
        
        return report_path


# ============================================================
# Main Entry Point
# ============================================================

def main():
    """Demo: Run law evolution"""
    
    evolver = Gen7LawEvolver(
        law_file="nostall_os/state/law.json",
        tracker_file="nostall_os/state/law_application_tracker.json"
    )
    
    print("\n" + "="*60)
    print("[Gen-7 Law Evolution Engine]")
    print("="*60)
    
    print(f"\nInitial State:")
    print(f"  Total Laws: {len(evolver.laws)}")
    print(f"  Avg Confidence: {sum(l.get('confidence', 0) for l in evolver.laws) / max(len(evolver.laws), 1):.3f}")
    print(f"  Current Generation: {evolver.current_generation}")
    
    # Execute evolution
    result = evolver.evolve_generation()
    
    print(f"\nEvolution Result:")
    print(f"  Generation: {result['generation']}")
    print(f"  Laws: {result['laws_before']} → {result['laws_after']}")
    print(f"  Mutations Created: {result['mutations_created']}")
    print(f"  Retired: {result['retired']}")
    print(f"  Confidence Delta: {result['avg_confidence_shift']:+.3f}")
    
    # Save report
    evolver.save_evolution_report()
    print(f"\n[Report saved to: nostall_os/state/law_evolution_report.md]")
    
    print("\n" + "="*60)
    print("[Gen-7 Evolution Complete]")
    print("="*60 + "\n")
    
    return result


if __name__ == "__main__":
    main()
