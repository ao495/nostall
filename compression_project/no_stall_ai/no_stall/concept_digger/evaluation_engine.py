"""Evaluation helpers for Concept-Digger fused concepts."""

from __future__ import annotations

from typing import Any, Dict, List


def evaluate_concept(concept: Dict[str, Any], drafts: List[Dict[str, Any]]) -> Dict[str, Any]:
    confidence = float(concept.get("confidence", 0.0))
    grounded_examples = concept.get("grounded_examples", [])
    relation_count = len(concept.get("causal_model", {}).get("causal_relations", []))
    structure_count = len(concept.get("structure", {}).get("structures", []))
    score = (confidence * 0.5) + (min(1.0, len(grounded_examples) / 5.0) * 0.2) + (min(1.0, relation_count / 4.0) * 0.15) + (min(1.0, structure_count / 4.0) * 0.15)
    return {
        "quality_score": round(score, 6),
        "confidence": round(confidence, 6),
        "grounded_example_count": len(grounded_examples),
        "causal_relation_count": relation_count,
        "structure_count": structure_count,
        "status": "promote" if score >= 0.55 else "observe",
    }
