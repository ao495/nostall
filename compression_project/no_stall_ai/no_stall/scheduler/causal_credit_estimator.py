from __future__ import annotations

from typing import Any, Dict, List


DEFAULT_WEIGHTS: Dict[str, float] = {
    "stability": 1.0,
    "drift": 0.7,
    "spike": 0.7,
    "external": 0.3,
}


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _mean(values: List[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _variance(values: List[float], mean: float) -> float:
    if len(values) <= 1:
        return 0.0
    return sum((v - mean) ** 2 for v in values) / len(values)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, _safe_float(v, lo)))


def estimate_causal_credit(
    entries: List[Dict[str, Any]],
    *,
    window_size: int = 30,
    score_scale: float = 0.05,
    delta_clamp: float = 0.10,
    min_samples_to_apply: int = 7,
    weights: Dict[str, float] | None = None,
) -> Dict[str, Any]:
    recent = [e for e in entries[-window_size:] if isinstance(e, dict)]
    if not recent:
        return {
            "applied": False,
            "reason": "no_entries",
            "sample_size": 0,
            "score": 0.0,
            "delta_rule_update_rate": 0.0,
            "confidence": 0.2,
            "means": {"stability": 0.0, "drift": 0.0, "spike": 0.0, "external": 0.0},
            "variance_total": 0.0,
            "weights": dict(DEFAULT_WEIGHTS),
        }

    w = dict(DEFAULT_WEIGHTS)
    if isinstance(weights, dict):
        for k in w.keys():
            if k in weights:
                w[k] = _safe_float(weights[k], w[k])

    stability_vals: List[float] = []
    drift_vals: List[float] = []
    spike_vals: List[float] = []
    external_vals: List[float] = []
    total_credit_vals: List[float] = []

    for row in recent:
        credit = row.get("credit", {})
        if not isinstance(credit, dict):
            credit = {}
        s = _safe_float(credit.get("stability", 0.0), 0.0)
        d = _safe_float(credit.get("drift", 0.0), 0.0)
        p = _safe_float(credit.get("spike", 0.0), 0.0)
        e = _safe_float(credit.get("external", 0.0), 0.0)
        stability_vals.append(s)
        drift_vals.append(d)
        spike_vals.append(p)
        external_vals.append(e)
        total_credit_vals.append(s + d + p + e)

    mu_s = _mean(stability_vals)
    mu_d = _mean(drift_vals)
    mu_p = _mean(spike_vals)
    mu_e = _mean(external_vals)
    mu_total = _mean(total_credit_vals)
    var_total = _variance(total_credit_vals, mu_total)

    score = (w["stability"] * mu_s) - (w["drift"] * mu_d) - (w["spike"] * mu_p) + (w["external"] * mu_e)
    delta = _clamp(score * score_scale, -abs(delta_clamp), abs(delta_clamp))

    # Confidence grows with lower variance and enough samples.
    raw_conf = 1.0 / (1.0 + max(0.0, var_total))
    sample_factor = min(1.0, len(recent) / float(max(1, window_size)))
    confidence = _clamp(raw_conf * sample_factor, 0.2, 1.0)

    applied = len(recent) >= max(1, min_samples_to_apply)
    if not applied:
        delta = 0.0

    return {
        "applied": applied,
        "reason": "ok" if applied else "insufficient_samples",
        "sample_size": len(recent),
        "score": round(score, 6),
        "delta_rule_update_rate": round(delta, 6),
        "confidence": round(confidence, 6),
        "means": {
            "stability": round(mu_s, 6),
            "drift": round(mu_d, 6),
            "spike": round(mu_p, 6),
            "external": round(mu_e, 6),
        },
        "variance_total": round(var_total, 6),
        "weights": {k: round(v, 6) for k, v in w.items()},
    }
