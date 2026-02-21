from __future__ import annotations

from typing import Any


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def predict_attractor_state(
    drift_avg_5: Any,
    explore_ratio: Any,
    success_trend: Any,
    rule_update_intensity: Any,
) -> str:
    drift = _safe_float(drift_avg_5, 0.0)
    explore = _safe_float(explore_ratio, 0.5)
    trend = _safe_float(success_trend, 0.0)
    rule_intensity = _safe_float(rule_update_intensity, 0.0)

    if drift > 0.35 and trend < -0.05:
        return "collapse"
    if drift < 0.22 and trend > 0.04:
        return "growth"
    if explore > 0.65 or rule_intensity > 0.35:
        return "exploration"
    return "stability"

