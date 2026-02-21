"""Causal View Mini for Concept-Digger."""

from __future__ import annotations

from typing import Any, Dict, List

from .common import clamp01, now_iso, safe_float


def _collect(events: List[Dict[str, Any]]) -> Dict[str, float]:
    n = 0
    rollback = 0.0
    difficulty = 0.0
    redundancy = 0.0
    variability = 0.0
    for ev in events:
        n += 1
        m = ev.get("metrics", {}) if isinstance(ev.get("metrics"), dict) else {}
        gate = ev.get("quality_gate", {}) if isinstance(ev.get("quality_gate"), dict) else {}
        rollback += 1.0 if bool(gate.get("rollback", False)) else 0.0
        difficulty += safe_float(m.get("semantic_difficulty"), 0.0)
        redundancy += safe_float(m.get("context_redundancy"), 0.0)
        variability += abs(safe_float(m.get("quality_delta"), 0.0))
    if n == 0:
        return {
            "rollback_rate": 0.0,
            "difficulty": 0.0,
            "redundancy": 0.0,
            "variability": 0.0,
            "samples": 0.0,
        }
    return {
        "rollback_rate": rollback / n,
        "difficulty": difficulty / n,
        "redundancy": redundancy / n,
        "variability": variability / n,
        "samples": float(n),
    }


def generate_causal_draft(source_events: List[Dict[str, Any]], mini_id: str = "causal_view_mini") -> Dict[str, Any]:
    c = _collect(source_events)
    relations = []
    conf_a = clamp01((1.0 - c["rollback_rate"]) * 0.7 + c["redundancy"] * 0.3)
    relations.append(
        {
            "if": "context_redundancy rises",
            "then": "rollback_rate tends to decrease",
            "confidence": round(conf_a, 6),
        }
    )
    conf_b = clamp01((c["difficulty"] * 0.6) + (c["variability"] * 0.4))
    relations.append(
        {
            "if": "semantic_difficulty rises",
            "then": "outcome_variability tends to increase",
            "confidence": round(conf_b, 6),
        }
    )
    novelty = clamp01((c["difficulty"] * 0.35) + (c["variability"] * 0.35) + 0.2)
    consistency = clamp01(1.0 - abs(c["rollback_rate"] - c["variability"]))
    complexity = clamp01((c["difficulty"] * 0.5) + (c["variability"] * 0.5))
    evidence = clamp01(c["samples"] / 100.0)
    correlation_match = clamp01((conf_a + conf_b) / 2.0)
    return {
        "timestamp": now_iso(),
        "mini_id": mini_id,
        "view": "causal",
        "draft": {
            "causal_relations": relations,
            "support": {
                "samples": int(c["samples"]),
                "correlation_match": round(correlation_match, 6),
            },
        },
        "metrics": {
            "novelty": round(novelty, 6),
            "consistency": round(consistency, 6),
            "complexity": round(complexity, 6),
            "evidence_strength": round(evidence, 6),
        },
    }
