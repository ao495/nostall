from __future__ import annotations

from typing import Mapping, Any


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def compute_xp_stability(signals: Mapping[str, Any]) -> float:
    """Compute 0..1 stability index for XP adaptation gate.

    Expected keys:
    - global_stability
    - drift
    - forecast_stability
    - volatility
    - xp_variance
    """
    global_stability = float(signals.get("global_stability") or 0.0)
    drift = abs(float(signals.get("drift") or 0.0))
    forecast_stability = float(signals.get("forecast_stability") or 0.0)
    volatility = float(signals.get("volatility") or 0.0)
    xp_variance = float(signals.get("xp_variance") or 0.0)

    # higher drift/volatility/variance means lower stability
    drift_term = 1.0 - _clamp(drift, 0.0, 1.0)
    vol_term = 1.0 - _clamp(volatility, 0.0, 1.0)
    var_term = 1.0 - _clamp(xp_variance, 0.0, 1.0)
    stability = (
        0.4 * _clamp(global_stability, 0.0, 1.0)
        + 0.2 * drift_term
        + 0.2 * _clamp(forecast_stability, 0.0, 1.0)
        + 0.1 * vol_term
        + 0.1 * var_term
    )
    return _clamp(stability, 0.0, 1.0)


def gate_xp_alpha(alpha: float | int | None, xp_stability: float | int | None) -> float:
    a = float(alpha or 0.0)
    s = _clamp(float(xp_stability or 0.0), 0.0, 1.0)
    return _clamp(a * (0.5 + 0.5 * s), 0.0, 1.0)


def gate_xp_decay(decay: float | int | None, xp_stability: float | int | None) -> float:
    d = float(decay or 0.0)
    s = _clamp(float(xp_stability or 0.0), 0.0, 1.0)
    return _clamp(d * (0.8 + 0.2 * s), 0.0, 1.0)


def gate_xp_boost(boost: float | int | None, xp_stability: float | int | None) -> float:
    b = float(boost or 0.0)
    s = _clamp(float(xp_stability or 0.0), 0.0, 1.0)
    return _clamp(b * (0.3 + 0.7 * s), -1.0, 1.0)

