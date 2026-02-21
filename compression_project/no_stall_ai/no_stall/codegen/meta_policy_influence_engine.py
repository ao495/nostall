from __future__ import annotations

from typing import Any, Mapping


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def compute_meta_policy_influence(
    *,
    stability_index: float,
    forecast_score: float,
    drift_avg: float,
    phase: str,
) -> float:
    """Compute raw influence signal in [0,1] from E8 policy-state signals."""
    phase_key = str(phase or "").strip().lower()
    phase_weight = 0.6
    if "converg" in phase_key:
        phase_weight = 0.8
    elif "turb" in phase_key:
        phase_weight = 0.4
    elif "adapt" in phase_key:
        phase_weight = 0.6

    raw = (
        0.45 * _clamp(stability_index, 0.0, 1.0)
        + 0.35 * _clamp(forecast_score, 0.0, 1.0)
        + 0.20 * (1.0 - _clamp(abs(drift_avg), 0.0, 1.0))
    )
    return _clamp(raw * phase_weight, 0.0, 1.0)


def scale_influence(
    meta_policy_phase: str,
    stability: float,
    drift: float,
    forecast: float,
) -> float:
    """Scale influence to tiny safe band [0.005, 0.02]."""
    raw = compute_meta_policy_influence(
        stability_index=stability,
        forecast_score=forecast,
        drift_avg=drift,
        phase=meta_policy_phase,
    )
    return _clamp(0.005 + (0.015 * raw), 0.005, 0.02)


def route_influence_to_distribution(
    influence_scale: float,
    distribution_biases: Mapping[str, Any],
) -> dict[str, float]:
    """Route influence to mini/step/mode distribution as tiny multiplicative nudges."""
    s = _clamp(influence_scale, 0.0, 0.02)
    mini = _safe_float(distribution_biases.get("mini_policy_bias", 0.0)) * (1.0 + 0.60 * s)
    step = _safe_float(distribution_biases.get("step_policy_bias", 0.0)) * (1.0 + 0.50 * s)
    mode = _safe_float(distribution_biases.get("mode_bias", 0.0)) * (1.0 + 0.40 * s)
    return {
        "mini_policy_bias": _clamp(mini, 0.0, 0.03),
        "step_policy_bias": _clamp(step, 0.0, 0.03),
        "mode_bias": _clamp(mode, 0.0, 0.02),
    }


def route_influence_to_score(influence_scale: float) -> float:
    """Return tiny multiplicative score factor [0, 0.02]."""
    return _clamp(_safe_float(influence_scale), 0.0, 0.02)
