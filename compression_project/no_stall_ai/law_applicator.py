"""Law applicator for Gen-6: Apply discovered laws to improve drafts.

Evaluates whether law conditions are met and generates refactoring
recommendations based on discovered patterns.
"""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime
from pathlib import Path


class LawApplicator:
    """Applies discovered laws to improve code/text quality."""

    def __init__(self, laws: List[Dict[str, Any]] = None):
        self.laws = laws or []
        self.application_log = []

    def check_applicable_laws(
        self, current_state: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Find laws applicable to current state.
        
        Returns list of {law, recommendation} tuples.
        """
        applicable = []

        for law in self.laws:
            if self._check_law_conditions(law, current_state):
                rec = {
                    "law_id": law.get("law_id"),
                    "law_name": law.get("name"),
                    "confidence": law.get("confidence", 0.0),
                    "conditions_met": True,
                    "effect": law.get("effect"),
                    "recommended_action": self._generate_action(law),
                    "expected_delta_boost": self._estimate_delta_boost(law),
                }
                applicable.append(rec)

        return applicable

    def _check_law_conditions(
        self, law: Dict[str, Any], state: Dict[str, Any]
    ) -> bool:
        """Check if law conditions are met in current state."""
        conditions = law.get("conditions", {})

        # Check each condition
        for key, required_value in conditions.items():
            if key == "min_confidence":
                if law.get("confidence", 0.0) < required_value:
                    return False

            elif key == "redundancy_decreasing":
                redundancy_grad = state.get("redundancy_gradient", 0.0)
                if redundancy_grad >= -0.05:  # Not decreasing
                    return False

            elif key == "structural_delta_positive":
                delta_dir = state.get("structural_delta_direction", "-")
                if delta_dir != "+":
                    return False

            elif key == "redundancy_stable":
                redundancy_grad = state.get("redundancy_gradient", 0.0)
                if abs(redundancy_grad) >= 0.05:  # Not stable
                    return False

            elif key == "redundancy_increasing":
                redundancy_grad = state.get("redundancy_gradient", 0.0)
                if redundancy_grad <= 0.05:  # Not increasing
                    return False

        return True

    def _generate_action(self, law: Dict[str, Any]) -> str:
        """Generate specific refactoring action from law."""
        law_name = law.get("name", "")
        
        if "API Elimination" in law_name:
            return (
                "Remove deprecated API calls and replace with modern alternatives. "
                "Review api_disappear_candidates for safe removal targets."
            )
        elif "Enhancement" in law_name:
            return (
                "Expand usage of core API patterns. "
                "These patterns are improving structure, increase their presence."
            )
        elif "Structure-Only" in law_name:
            return (
                "Refactor code organization without changing API surface. "
                "Focus on clarity, modularity, and semantic richness."
            )
        else:
            return "Apply pattern matching: " + law.get("effect", "Unknown")

    def _estimate_delta_boost(self, law: Dict[str, Any]) -> float:
        """Estimate expected delta improvement from law application."""
        confidence = law.get("confidence", 0.0)
        evidence = law.get("evidence_count", 1)
        
        # Base boost from confidence
        base_boost = confidence * 0.15  # Max 0.15 delta from one law
        
        # Evidence multiplier (more evidence = more reliable)
        evidence_mult = min(evidence / 5.0, 1.5)  # Cap at 1.5x
        
        boost = base_boost * evidence_mult
        return round(min(boost, 0.25), 4)  # Cap at 0.25 delta


class LawApplicationTracker:
    """Tracks success rate of law applications."""

    def __init__(self):
        self.applications = []
        self.success_counts = {}
        self.total_applications = {}
        self.success_rates = {}

    def record_application(
        self,
        law_id: str,
        applied: bool,
        delta_before: float,
        delta_after: float,
        metadata: Dict[str, Any] = None,
    ) -> None:
        """Record a law application and its outcome."""
        
        delta_improvement = delta_after - delta_before
        success = delta_improvement > 0.01  # Success if delta improved by 1%+

        entry = {
            "law_id": law_id,
            "applied": applied,
            "delta_before": round(delta_before, 4),
            "delta_after": round(delta_after, 4),
            "delta_improvement": round(delta_improvement, 4),
            "success": success,
            "timestamp": datetime.now().isoformat(),
        }
        
        if metadata:
            entry["metadata"] = metadata

        self.applications.append(entry)

        # Update counters
        self.total_applications[law_id] = self.total_applications.get(law_id, 0) + 1
        if success:
            self.success_counts[law_id] = self.success_counts.get(law_id, 0) + 1

        # Refresh rolling success rate for this law
        current_rate = self.get_success_rate(law_id)
        self.success_rates[law_id] = round(current_rate, 4)

        # Ensure metadata records current success rate
        if metadata is None:
            metadata = {}
        metadata.setdefault('success_rate', current_rate)
        entry['metadata'] = metadata

    def get_success_rate(self, law_id: str) -> float:
        """Get success rate for specific law."""
        if law_id not in self.total_applications:
            return 0.0
        
        total = self.total_applications[law_id]
        if total == 0:
            return 0.0
        
        successes = self.success_counts.get(law_id, 0)
        return successes / total

    def get_law_stats(self) -> Dict[str, Any]:
        """Get aggregated law application statistics."""
        return {
            "total_applications": len(self.applications),
            "success_counts": self.success_counts.copy(),
            "total_counts": self.total_applications.copy(),
            "success_rates": {
                law_id: self.get_success_rate(law_id)
                for law_id in self.total_applications.keys()
            },
            "last_10_applications": self.applications[-10:],
        }

    def get_best_laws(self, min_applications: int = 2) -> List[Dict[str, Any]]:
        """Get laws ranked by success rate (with min application threshold)."""
        candidates = []
        
        for law_id, total in self.total_applications.items():
            if total >= min_applications:
                success_rate = self.get_success_rate(law_id)
                candidates.append({
                    "law_id": law_id,
                    "success_rate": round(success_rate, 3),
                    "applications": total,
                    "successes": self.success_counts.get(law_id, 0),
                })
        
        return sorted(candidates, key=lambda x: x["success_rate"], reverse=True)

    def persist_tracker(self, output_path: Path) -> bool:
        """Save tracker state to file."""
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            data = {
                "tracker_type": "law_application_success",
                "total_applications": len(self.applications),
                "success_counts": self.success_counts.copy(),
                "total_counts": self.total_applications.copy(),
                "success_rates": {
                    law_id: self.get_success_rate(law_id)
                    for law_id in self.total_applications.keys()
                },
                "last_updated": datetime.now().isoformat(),
                "application_log": self.applications[-50:],  # Keep last 50
            }
            
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            
            return True
        except Exception as e:
            print(f"Error persisting tracker: {e}")
            return False

    def load_tracker(self, input_path: Path) -> bool:
        """Load tracker state from file."""
        try:
            if input_path.exists():
                with open(input_path, "r") as f:
                    data = json.load(f)
                    self.success_counts = data.get("success_counts", {})
                    self.total_applications = data.get("total_counts", {})
                    self.applications = data.get("application_log", [])
                return True
            return False
        except Exception as e:
            print(f"Error loading tracker: {e}")
            return False
