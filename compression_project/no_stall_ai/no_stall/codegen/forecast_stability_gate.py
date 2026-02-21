from __future__ import annotations

from typing import Any, Mapping, Sequence
import math


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def compute_forecast_stability(history: Sequence[Mapping[str, Any]], window: int = 10) -> float:
    """
    Compute stability from recent forecast volatility.
    Stability = 1 - stddev(last N forecast values), clamped to [0,1].
    """
    rows = [dict(h) for h in history if isinstance(h, Mapping)]
    if not rows:
        return 0.0

    values = []
    for row in rows:
        v = _safe_float(row.get("forecast"))
        if v is None:
            v = _safe_float(row.get("fusion_stable_pattern_forecast"))
        if v is not None:
            values.append(float(v))
    if not values:
        return 0.0

    n = max(2, int(window))
    values = values[-n:]
    mean = sum(values) / len(values)
    var = sum((x - mean) ** 2 for x in values) / len(values)
    stddev = math.sqrt(var)
    return _clamp01(1.0 - stddev)


def apply_forecast_stability_gate(forecast_prior: float, stability: float) -> float:
    """
    Dampen short-term spikes while keeping signal alive.
    """
    factor = 0.5 + (0.5 * _clamp01(stability))
    return _clamp01(float(forecast_prior)) * factor
