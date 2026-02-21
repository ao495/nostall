"""Phenomenon View Mini for Concept-Digger."""

from __future__ import annotations

from typing import Any, Dict, List

from .common import clamp01, now_iso, safe_float


def _extract_examples(events: List[Dict[str, Any]], max_items: int = 5) -> List[Dict[str, Any]]:
    examples: List[Dict[str, Any]] = []
    for ev in events[:max_items]:
        metrics = ev.get("metrics", {}) if isinstance(ev.get("metrics"), dict) else {}
        gate = ev.get("quality_gate", {}) if isinstance(ev.get("quality_gate"), dict) else {}
        examples.append(
            {
                "pattern": "rollback_event" if bool(gate.get("rollback", False)) else "stable_event",
                "example": (
                    f"difficulty={safe_float(metrics.get('semantic_difficulty'), 0.0):.3f}, "
                    f"redundancy={safe_float(metrics.get('context_redundancy'), 0.0):.3f}, "
                    f"quality_delta={safe_float(metrics.get('quality_delta'), 0.0):.3f}"
                ),
            }
        )
    return examples


def generate_phenomenon_draft(source_events: List[Dict[str, Any]], mini_id: str = "phenomenon_view_mini") -> Dict[str, Any]:
    examples = _extract_examples(source_events, max_items=6)
    rollback_count = 0
    for ev in source_events:
        gate = ev.get("quality_gate", {}) if isinstance(ev.get("quality_gate"), dict) else {}
        rollback_count += 1 if bool(gate.get("rollback", False)) else 0
    n = max(1, len(source_events))
    rollback_rate = rollback_count / n
    novelty = clamp01(0.2 + (len(examples) / 10.0))
    consistency = clamp01(1.0 - rollback_rate)
    complexity = clamp01(0.25 + rollback_rate * 0.5)
    evidence = clamp01(len(source_events) / 120.0)
    return {
        "timestamp": now_iso(),
        "mini_id": mini_id,
        "view": "phenomenon",
        "draft": {
            "phenomena": examples,
            "support": {
                "instances": len(source_events),
                "novelty": round(novelty, 6),
            },
        },
        "metrics": {
            "novelty": round(novelty, 6),
            "consistency": round(consistency, 6),
            "complexity": round(complexity, 6),
            "evidence_strength": round(evidence, 6),
        },
    }
