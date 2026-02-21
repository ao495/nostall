from __future__ import annotations

from typing import Any, Mapping


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def combine_forecast_signals(
    e5_forecast: float | Mapping[str, Any],
    e8_forecast: Mapping[str, Any],
) -> dict[str, Any]:
    """Combine E5/E8 forecasts with E8 preference and consistency scoring."""
    if isinstance(e5_forecast, Mapping):
        e5 = _safe_float(
            e5_forecast.get("predicted_stability", e5_forecast.get("forecast", e5_forecast.get("score", 0.0)))
        )
    else:
        e5 = _safe_float(e5_forecast)

    e8_prob = _safe_float(e8_forecast.get("next_transition_prob"))
    # Convert transition probability into stability-like forecast influence.
    e8 = _clamp01(1.0 - e8_prob)

    conflict = abs(e5 - e8)
    if conflict > 0.30:
        # Conflict resolution: prefer higher-layer meta-policy signal.
        global_score = _clamp01((0.2 * e5) + (0.8 * e8))
        primary_driver = "meta_policy"
    else:
        global_score = _clamp01((0.4 * e5) + (0.6 * e8))
        primary_driver = "meta_policy" if e8 >= e5 else "e5_forecast"

    consistency = _clamp01(1.0 - conflict)
    risk = 1.0 - global_score
    if risk >= 0.66:
        risk_class = "high"
    elif risk >= 0.33:
        risk_class = "medium"
    else:
        risk_class = "low"

    return {
        "global_forecast_score": global_score,
        "consistency": consistency,
        "primary_driver": primary_driver,
        "risk_class": risk_class,
        "e5_component": _clamp01(e5),
        "e8_component": _clamp01(e8),
    }
