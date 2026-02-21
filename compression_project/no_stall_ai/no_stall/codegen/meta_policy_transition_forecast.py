from __future__ import annotations

from typing import Any, Mapping, Sequence


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _latest_transition_type(history: Sequence[Mapping[str, Any]]) -> str:
    for row in reversed([r for r in history if isinstance(r, Mapping)]):
        tr = row.get("meta_policy_transitions")
        if not isinstance(tr, Mapping):
            continue
        points = tr.get("transition_points")
        if not isinstance(points, list) or not points:
            continue
        last = points[-1] if isinstance(points[-1], Mapping) else {}
        reasons = last.get("reasons") if isinstance(last, Mapping) else []
        if isinstance(reasons, list) and reasons:
            first = reasons[0]
            if isinstance(first, Mapping):
                typ = str(first.get("type") or "").strip()
                if typ:
                    return typ
    return "regime_shift"


def forecast_next_transition(history: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Forecast next meta-policy transition probability/type/horizon."""
    rows = [r for r in history if isinstance(r, Mapping)]
    if not rows:
        return {
            "next_transition_prob": 0.0,
            "predicted_transition_type": "regime_shift",
            "predicted_time_horizon": 10,
            "transition_type_distribution": {
                "regime_shift": 0.34,
                "drift_spike": 0.33,
                "stability_crash": 0.33,
            },
        }

    tail = rows[-40:]
    drift_avg_vals: list[float] = []
    drift_accel_vals: list[float] = []
    intensity_vals: list[float] = []
    stability_vals: list[float] = []
    phase_vals: list[str] = []

    for row in tail:
        d = row.get("meta_policy_drift")
        if isinstance(d, Mapping):
            drift_avg_vals.append(_safe_float(d.get("avg_drift")))
            drift_accel_vals.append(_safe_float(d.get("drift_accel")))
        ti = row.get("meta_policy_transition_intensity")
        if isinstance(ti, Mapping):
            intensity_vals.append(_safe_float(ti.get("avg_transition_strength")))
        stability_vals.append(_clamp01(_safe_float(row.get("meta_policy_stability_score"))))
        phase = str(row.get("meta_policy_phase") or "").strip()
        if phase:
            phase_vals.append(phase)

    avg_drift = sum(drift_avg_vals) / len(drift_avg_vals) if drift_avg_vals else 0.0
    avg_accel = sum(abs(x) for x in drift_accel_vals) / len(drift_accel_vals) if drift_accel_vals else 0.0
    avg_intensity = sum(intensity_vals) / len(intensity_vals) if intensity_vals else 0.0
    latest_stability = stability_vals[-1] if stability_vals else 0.0

    # Higher drift/intensity and lower stability imply imminent transition.
    prob = _clamp01(
        (0.40 * _clamp01(avg_drift))
        + (0.20 * _clamp01(avg_accel))
        + (0.25 * _clamp01(avg_intensity))
        + (0.15 * (1.0 - latest_stability))
    )

    # Distribution bias by recent phase.
    base = {
        "regime_shift": 0.34,
        "drift_spike": 0.33,
        "stability_crash": 0.33,
    }
    if phase_vals:
        latest_phase = phase_vals[-1]
        if latest_phase == "Converging":
            base["regime_shift"] += 0.08
            base["stability_crash"] -= 0.05
        elif latest_phase == "Turbulent":
            base["drift_spike"] += 0.08
            base["stability_crash"] += 0.05
            base["regime_shift"] -= 0.08
    total = sum(max(0.0, v) for v in base.values())
    dist = {k: max(0.0, v) / total if total > 0 else 1.0 / 3.0 for k, v in base.items()}
    predicted_type = max(dist.items(), key=lambda kv: kv[1])[0]

    # Higher probability means shorter horizon.
    horizon = int(round(2 + (10 * (1.0 - prob))))
    horizon = max(1, min(12, horizon))

    # Nudge by observed recent explicit transition type.
    recent_type = _latest_transition_type(tail)
    if recent_type in dist:
        dist[recent_type] = min(1.0, dist[recent_type] + 0.05)
        norm = sum(dist.values())
        if norm > 0:
            dist = {k: v / norm for k, v in dist.items()}
        predicted_type = max(dist.items(), key=lambda kv: kv[1])[0]

    return {
        "next_transition_prob": float(prob),
        "predicted_transition_type": predicted_type,
        "predicted_time_horizon": horizon,
        "transition_type_distribution": dist,
    }
