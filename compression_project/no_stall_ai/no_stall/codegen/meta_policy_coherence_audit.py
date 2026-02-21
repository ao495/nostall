from __future__ import annotations

from typing import Any, Mapping, Sequence


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def _mean(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def compute_meta_policy_coherence_score(
    *,
    policy_vectors: Sequence[Sequence[float]],
    drift_series: Sequence[float],
    stability_series: Sequence[float],
    transition_intensity_series: Sequence[float],
) -> float:
    """Compute coherence score [0,1] from policy-vector continuity and stability trends."""
    vector_diffs: list[float] = []
    prev: list[float] | None = None
    for raw in policy_vectors:
        vec = [_safe_float(v) for v in raw]
        if not vec:
            continue
        if prev is not None:
            n = min(len(prev), len(vec))
            if n > 0:
                dist = sum((vec[i] - prev[i]) ** 2 for i in range(n)) ** 0.5
                vector_diffs.append(dist)
        prev = vec
    # 0 diff is ideal. normalize by an empirical ceiling to keep [0,1].
    vector_consistency = 1.0 - _clamp(_mean(vector_diffs) / 1.5, 0.0, 1.0)

    drift_vals = [abs(_safe_float(x)) for x in drift_series]
    drift_recent = _mean(drift_vals[-10:]) if drift_vals else 0.0
    drift_base = _mean(drift_vals[:-10]) if len(drift_vals) > 10 else drift_recent
    drift_convergence = 1.0 - _clamp((drift_recent + max(0.0, drift_recent - drift_base)) / 1.0, 0.0, 1.0)

    transition_vals = [_clamp(_safe_float(x), 0.0, 1.0) for x in transition_intensity_series]
    transition_calm = 1.0 - _clamp(_mean(transition_vals), 0.0, 1.0)

    stability_vals = [_clamp(_safe_float(x), 0.0, 1.0) for x in stability_series]
    if stability_vals:
        head = _mean(stability_vals[: max(1, len(stability_vals) // 3)])
        tail = _mean(stability_vals[-max(1, len(stability_vals) // 3):])
        stability_gain = _clamp(0.5 + 0.5 * (tail - head), 0.0, 1.0)
    else:
        stability_gain = 0.0

    score = (
        0.35 * vector_consistency
        + 0.25 * drift_convergence
        + 0.20 * transition_calm
        + 0.20 * stability_gain
    )
    return _clamp(score, 0.0, 1.0)


def classify_meta_policy_coherence_state(coherence_score: float) -> str:
    score = _clamp(_safe_float(coherence_score), 0.0, 1.0)
    if score >= 0.72:
        return "coherent"
    if score >= 0.45:
        return "mixed"
    return "divergent"


def classify_meta_policy_self_audit_state(
    *,
    coherence_score: float,
    coherence_state: str,
    meta_policy_phase: str,
    stability_index: float,
    drift_avg: float,
    transition_intensity: float,
) -> str:
    phase = str(meta_policy_phase or "").strip().lower()
    coherence = _clamp(_safe_float(coherence_score), 0.0, 1.0)
    stability = _clamp(_safe_float(stability_index), 0.0, 1.0)
    drift = abs(_safe_float(drift_avg))
    transition = _clamp(_safe_float(transition_intensity), 0.0, 1.0)

    if coherence >= 0.82 and stability >= 0.75 and transition <= 0.06 and drift <= 0.03:
        return "Overfit_policy"
    if coherence <= 0.35 and stability <= 0.45:
        return "Underfit_policy"
    if "adapt" in phase or transition >= 0.20:
        return "Exploration_bias"
    if stability >= 0.72 and drift <= 0.04 and str(coherence_state or "") == "coherent":
        return "Stability_bias"
    return "Balanced_policy"


def compute_meta_policy_coherence_influence(
    coherence_score: float,
    coherence_state: str,
    self_audit_state: str,
) -> float:
    """Return tiny multiplicative influence in [0, 0.02]."""
    base = 0.008 + 0.012 * _clamp(_safe_float(coherence_score), 0.0, 1.0)
    state_key = str(coherence_state or "").strip().lower()
    audit_key = str(self_audit_state or "").strip()
    if state_key == "divergent":
        base *= 0.65
    elif state_key == "mixed":
        base *= 0.85

    if audit_key == "Overfit_policy":
        base *= 0.80
    elif audit_key == "Underfit_policy":
        base *= 0.70
    elif audit_key == "Exploration_bias":
        base *= 0.90
    elif audit_key == "Stability_bias":
        base *= 1.00
    else:
        base *= 1.05
    return _clamp(base, 0.0, 0.02)

