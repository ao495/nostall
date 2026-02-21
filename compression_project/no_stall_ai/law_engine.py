"""Law extraction engine for Gen-5 civilization.

Converts detected patterns into extractable laws that can
be stored, ranked, and reused for self-improvement.
"""

import json
from typing import Any, Dict, List, Optional
from datetime import datetime
from pathlib import Path
import hashlib


class LawEngine:
    """Converts patterns into discoverable laws."""

    def __init__(self):
        self.laws = {}
        self.law_evidence = {}  # law_id -> [evidence cycles]

    def generate_laws(self, patterns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert detected patterns into law candidates.
        
        Returns list of law objects with:
        - law_id: hashable identifier
        - name: human readable pattern name
        - conditions: what triggers this law
        - effect: expected structural shift
        - evidence_count: number of supporting cycles
        - confidence: 0.0-1.0
        """
        law_candidates = []

        for pattern in patterns:
            if pattern.get("confidence", 0.0) >= 0.4:
                law = self._pattern_to_law(pattern)
                law_candidates.append(law)

        return law_candidates

    def _pattern_to_law(self, pattern: Dict[str, Any]) -> Dict[str, Any]:
        """Convert single pattern to law candidate."""
        pattern_id = pattern.get("pattern_id", "unknown")
        pattern_type = pattern.get("type", "unknown")
        confidence = pattern.get("confidence", 0.0)
        evidence_cycles = pattern.get("evidence_cycles", [])

        # Generate law_id from pattern
        law_id = self._generate_law_id(pattern_type)

        # Translate pattern to law
        redundancy_dir = pattern.get("redundancy_direction", "flat")
        delta_dir = pattern.get("structural_delta_direction", "-")

        if redundancy_dir == "↓" and delta_dir == "+":
            law_name = "API Elimination Improves Structure"
            law_conditions = {
                "redundancy_decreasing": True,
                "structural_delta_positive": True,
                "min_confidence": 0.5,
            }
            law_effect = "When API usage decreases AND structure improves → API is safe to remove"

        elif redundancy_dir == "↑" and delta_dir == "+":
            law_name = "API Enhancement Pattern"
            law_conditions = {
                "redundancy_increasing": True,
                "structural_delta_positive": True,
                "min_confidence": 0.5,
            }
            law_effect = "When API usage increases AND structure improves → API is core pattern"

        elif redundancy_dir == "flat" and delta_dir == "+":
            law_name = "Structure-Only Improvement"
            law_conditions = {
                "redundancy_stable": True,
                "structural_delta_positive": True,
                "min_confidence": 0.4,
            }
            law_effect = "When redundancy is stable BUT structure improves → Refactor without API changes"

        else:
            law_name = f"Pattern {pattern_type}"
            law_conditions = {"pattern_type": pattern_type}
            law_effect = "Unknown pattern detected - requires human review"

        law = {
            "law_id": law_id,
            "name": law_name,
            "type": pattern_type,
            "conditions": law_conditions,
            "effect": law_effect,
            "evidence_count": len(evidence_cycles),
            "evidence_cycles": evidence_cycles,
            "confidence": confidence,
            "discovered_at": datetime.now().isoformat(),
            "source_pattern": pattern_id,
        }

        return law

    def _generate_law_id(self, pattern_type: str) -> str:
        """Generate unique law ID from pattern type."""
        hash_input = f"{pattern_type}_{datetime.now().isoformat()}"
        hash_short = hashlib.md5(hash_input.encode()).hexdigest()[:8]
        return f"law_{hash_short}"

    def rank_laws(
        self, laws: List[Dict[str, Any]], by_metric: str = "confidence"
    ) -> List[Dict[str, Any]]:
        """Rank laws by specified metric."""
        if by_metric == "confidence":
            return sorted(laws, key=lambda l: l.get("confidence", 0.0), reverse=True)
        elif by_metric == "evidence":
            return sorted(laws, key=lambda l: l.get("evidence_count", 0), reverse=True)
        else:
            return laws

    def persist_laws(self, laws: List[Dict[str, Any]], output_path: Path) -> bool:
        """Save discovered laws to file."""
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Load existing laws if any
            existing_laws = {}
            if output_path.exists():
                with open(output_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    existing_laws = {l["law_id"]: l for l in data.get("discovered_laws", [])}
            
            # Merge with new laws
            for law in laws:
                existing_laws[law["law_id"]] = law
            
            # Save
            output_data = {
                "discovered_laws": list(existing_laws.values()),
                "total_laws": len(existing_laws),
                "last_updated": datetime.now().isoformat(),
            }
            
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(output_data, f, indent=2, ensure_ascii=False)
            
            return True
        except Exception as e:
            print(f"Error persisting laws: {e}")
            return False

    def load_laws(self, input_path: Path) -> List[Dict[str, Any]]:
        """Load laws from file."""
        try:
            if input_path.exists():
                with open(input_path, "r") as f:
                    data = json.load(f)
                    return data.get("discovered_laws", [])
            return []
        except Exception as e:
            print(f"Error loading laws: {e}")
            return []

    def apply_law(
        self, law: Dict[str, Any], current_state: Dict[str, Any]
    ) -> Optional[str]:
        """Check if law applies to current state.
        
        Returns law recommendation if conditions met.
        """
        conditions = law.get("conditions", {})
        
        # Simple condition checking
        for key, required_value in conditions.items():
            if key == "min_confidence":
                if law.get("confidence", 0.0) < required_value:
                    return None
            elif key == "redundancy_decreasing":
                if current_state.get("redundancy_gradient", 0.0) >= -0.05:
                    return None
            elif key == "structural_delta_positive":
                if current_state.get("structural_delta_direction", "-") != "+":
                    return None
        
        return law.get("effect", "Apply this pattern")
