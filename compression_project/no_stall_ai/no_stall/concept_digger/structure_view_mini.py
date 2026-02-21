"""Structure View Mini for Concept-Digger."""

from __future__ import annotations

from typing import Any, Dict, List

from .common import clamp01, now_iso, safe_float


def _extract_signal_pack(events: List[Dict[str, Any]]) -> Dict[str, float]:
    rollback = 0.0
    difficulty = 0.0
    redundancy = 0.0
    depth = 0.0
    n = 0
    for ev in events:
        n += 1
        metrics = ev.get("metrics", {}) if isinstance(ev.get("metrics"), dict) else {}
        gate = ev.get("quality_gate", {}) if isinstance(ev.get("quality_gate"), dict) else {}
        rollback += 1.0 if bool(gate.get("rollback", False)) else 0.0
        difficulty += safe_float(metrics.get("semantic_difficulty"), 0.0)
        redundancy += safe_float(metrics.get("context_redundancy"), 0.0)
        depth += safe_float(metrics.get("exploration_depth"), safe_float(ev.get("exploration_depth"), 0.0))
    if n == 0:
        return {"rollback_rate": 0.0, "difficulty": 0.0, "redundancy": 0.0, "depth": 0.0}
    return {
        "rollback_rate": rollback / n,
        "difficulty": difficulty / n,
        "redundancy": redundancy / n,
        "depth": depth / n,
    }


def generate_structure_draft(source_events: List[Dict[str, Any]], mini_id: str = "structure_view_mini") -> Dict[str, Any]:
    sig = _extract_signal_pack(source_events)
    axis_strength = clamp01(1.0 - sig["rollback_rate"])
    cluster_groups = 2 + int(sig["difficulty"] * 4)
    hierarchy_levels = 2 + int(sig["depth"] / 4.0) if sig["depth"] > 0 else 2
    novelty = clamp01((sig["difficulty"] * 0.4) + (sig["redundancy"] * 0.3) + 0.2)
    consistency = clamp01(1.0 - abs(sig["rollback_rate"] - sig["redundancy"]))
    complexity = clamp01((sig["difficulty"] * 0.6) + (sig["depth"] / 20.0))
    evidence = clamp01(min(1.0, len(source_events) / 100.0))

    return {
        "timestamp": now_iso(),
        "mini_id": mini_id,
        "view": "structure",
        "draft": {
            "structures": [
                {"type": "axis", "name": "stability-axis", "strength": round(axis_strength, 6)},
                {"type": "cluster", "groups": int(cluster_groups)},
                {"type": "hierarchy", "levels": int(hierarchy_levels)},
            ],
            "support": {
                "evidence_count": len(source_events),
                "consistency": round(consistency, 6),
            },
        },
        "metrics": {
            "novelty": round(novelty, 6),
            "consistency": round(consistency, 6),
            "complexity": round(complexity, 6),
            "evidence_strength": round(evidence, 6),
        },
    }
