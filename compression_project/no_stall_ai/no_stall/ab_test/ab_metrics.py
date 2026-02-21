"""Metrics helpers for A/B replay."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any, Dict


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def estimate_tokens(payload: Any) -> int:
    """Rough token estimate compatible with existing no_stall style."""
    if payload is None:
        return 0
    if isinstance(payload, str):
        text = payload
    else:
        text = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return max(1, len(text) // 4)


def normalize_quality(value: Any) -> float:
    """Normalize quality values to 0-1."""
    val = _safe_float(value, default=0.0)
    if val > 1.0:
        val = val / 100.0
    return max(0.0, min(1.0, val))


def lexical_coherence(text: str) -> float:
    """Lightweight coherence proxy based on lexical diversity and length."""
    if not text:
        return 0.0
    tokens = [t for t in text.strip().split() if t]
    if not tokens:
        return 0.0
    unique_ratio = len(set(tokens)) / len(tokens)
    length_factor = min(1.0, math.log2(len(tokens) + 1) / 8.0)
    score = (0.7 * unique_ratio) + (0.3 * length_factor)
    return max(0.0, min(1.0, score))


def quality_from_record(record: Dict[str, Any], prefix: str = "") -> float:
    """Pick quality from common keys with optional baseline/candidate prefix."""
    key_order = [
        f"{prefix}quality",
        f"{prefix}quality_score",
        f"{prefix}coherence",
        f"{prefix}confidence",
        "quality_score",
        "coherence",
        "confidence",
    ]
    for key in key_order:
        if key in record:
            return normalize_quality(record.get(key))
    return 0.0


def sigma_from_record(record: Dict[str, Any], prefix: str = "") -> float:
    key_order = [f"{prefix}sigma", "sigma"]
    for key in key_order:
        if key in record:
            return normalize_quality(record.get(key))
    return 0.0


def coherence_from_record(record: Dict[str, Any], output_text: str, prefix: str = "") -> float:
    key_order = [f"{prefix}coherence", "coherence"]
    for key in key_order:
        if key in record:
            return normalize_quality(record.get(key))
    return lexical_coherence(output_text)


@dataclass
class GateThreshold:
    coherence: float = 0.65
    sigma: float = 0.90


def gate_check(coherence: float, sigma: float, threshold: GateThreshold) -> Dict[str, Any]:
    rollback = coherence < threshold.coherence or sigma < threshold.sigma
    reasons = []
    if coherence < threshold.coherence:
        reasons.append("low_coherence")
    if sigma < threshold.sigma:
        reasons.append("low_sigma")
    return {
        "rollback": rollback,
        "reasons": reasons,
        "threshold": {
            "coherence": threshold.coherence,
            "sigma": threshold.sigma,
        },
    }


def aggregate_metrics(rows: list[Dict[str, Any]]) -> Dict[str, Any]:
    if not rows:
        return {
            "count": 0,
            "avg_cost_reduction_ratio": 0.0,
            "avg_quality_delta": 0.0,
            "rollback_rate": 0.0,
        }

    baseline_cost = sum(_safe_float(r["metrics"].get("baseline_cost"), 0.0) for r in rows)
    final_cost = sum(_safe_float(r["metrics"].get("final_cost"), 0.0) for r in rows)
    quality_delta = [r["metrics"].get("quality_delta", 0.0) for r in rows]
    rollback_count = sum(1 for r in rows if r.get("quality_gate", {}).get("rollback", False))

    reduction_ratio = 0.0
    if baseline_cost > 0:
        reduction_ratio = max(0.0, min(1.0, (baseline_cost - final_cost) / baseline_cost))

    return {
        "count": len(rows),
        "avg_cost_reduction_ratio": round(reduction_ratio, 6),
        "avg_quality_delta": round(sum(quality_delta) / len(quality_delta), 6),
        "rollback_rate": round(rollback_count / len(rows), 6),
        "rollback_count": rollback_count,
        "baseline_total_cost": round(baseline_cost, 3),
        "final_total_cost": round(final_cost, 3),
    }
