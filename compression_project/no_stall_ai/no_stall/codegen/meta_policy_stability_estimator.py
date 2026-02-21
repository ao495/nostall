from __future__ import annotations

from typing import Any, Mapping, Sequence


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def compute_meta_policy_stability_index(history: Sequence[Mapping[str, Any]]) -> float:
    """Compute scalar stability index [0,1] from drift/regime/transition signals."""
    rows = [r for r in history if isinstance(r, Mapping)]
    if not rows:
        return 0.0

    drift_vals: list[float] = []
    drift_accel_vals: list[float] = []
    drift_var_vals: list[float] = []
    transition_rate_vals: list[float] = []
    transition_strength_vals: list[float] = []
    regime_scores: list[float] = []

    regime_map = {"Stable": 1.0, "Adaptive": 0.6, "Unstable": 0.2}

    for row in rows[-40:]:
        d = row.get("meta_policy_drift")
        if isinstance(d, Mapping):
            drift_vals.append(_safe_float(d.get("avg_drift")))
            drift_accel_vals.append(_safe_float(d.get("drift_accel")))
            drift_var_vals.append(_safe_float(d.get("variance")))
        ti = row.get("meta_policy_transition_intensity")
        if isinstance(ti, Mapping):
            transition_rate_vals.append(_safe_float(ti.get("transition_rate")))
            transition_strength_vals.append(_safe_float(ti.get("avg_transition_strength")))
        regime = str(row.get("meta_policy_regime") or "").strip()
        if regime:
            regime_scores.append(regime_map.get(regime, 0.5))

    avg_drift = sum(drift_vals) / len(drift_vals) if drift_vals else 0.0
    avg_accel = sum(abs(v) for v in drift_accel_vals) / len(drift_accel_vals) if drift_accel_vals else 0.0
    avg_var = sum(drift_var_vals) / len(drift_var_vals) if drift_var_vals else 0.0
    avg_transition_rate = (
        sum(transition_rate_vals) / len(transition_rate_vals) if transition_rate_vals else 0.0
    )
    avg_transition_strength = (
        sum(transition_strength_vals) / len(transition_strength_vals)
        if transition_strength_vals
        else 0.0
    )
    avg_regime_score = sum(regime_scores) / len(regime_scores) if regime_scores else 0.5

    # Higher drift/accel/variance/transition turbulence decreases stability.
    risk = (
        0.35 * _clamp01(avg_drift)
        + 0.15 * _clamp01(avg_accel)
        + 0.15 * _clamp01(avg_var)
        + 0.20 * _clamp01(avg_transition_rate)
        + 0.15 * _clamp01(avg_transition_strength)
    )
    base_stability = 1.0 - _clamp01(risk)
    out = (0.7 * base_stability) + (0.3 * _clamp01(avg_regime_score))
    return _clamp01(out)
