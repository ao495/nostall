from __future__ import annotations

from typing import Any, Mapping


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def extract_meta_policy_parameters(record: Mapping[str, Any]) -> dict[str, Any]:
    vector_raw = record.get("meta_policy_vector")
    vector = []
    if isinstance(vector_raw, list):
        vector = [_clamp(_safe_float(v), -1.0, 1.0) for v in vector_raw]
    return {
        "vector": vector,
        "stability_index": _clamp(_safe_float(record.get("meta_policy_stability_index")), 0.0, 1.0),
        "coherence_score": _clamp(_safe_float(record.get("meta_policy_coherence_score")), 0.0, 1.0),
        "forecast_score": _clamp(_safe_float(record.get("meta_policy_global_forecast_score")), 0.0, 1.0),
        "drift_avg": abs(
            _safe_float((record.get("meta_policy_drift") or {}).get("avg_drift"))
            if isinstance(record.get("meta_policy_drift"), Mapping)
            else _safe_float(record.get("meta_policy_drift_avg"))
        ),
    }


def compute_meta_policy_loss(record: Mapping[str, Any]) -> float:
    p = extract_meta_policy_parameters(record)
    loss = (
        0.35 * (1.0 - p["stability_index"])
        + 0.25 * _clamp(p["drift_avg"], 0.0, 1.0)
        + 0.20 * (1.0 - p["coherence_score"])
        + 0.20 * (1.0 - p["forecast_score"])
    )
    return _clamp(loss, 0.0, 1.0)


def compute_meta_policy_update(loss: float, params: Mapping[str, Any], lr: float = 0.03) -> dict[str, Any]:
    vec = params.get("vector", [])
    if not isinstance(vec, list):
        vec = []
    lr_eff = _clamp(_safe_float(lr), 0.0, 0.2)
    loss_f = _clamp(_safe_float(loss), 0.0, 1.0)
    stability = _clamp(_safe_float(params.get("stability_index")), 0.0, 1.0)
    coherence = _clamp(_safe_float(params.get("coherence_score")), 0.0, 1.0)
    forecast = _clamp(_safe_float(params.get("forecast_score")), 0.0, 1.0)
    target = _clamp((0.5 * stability) + (0.3 * coherence) + (0.2 * forecast), 0.0, 1.0)
    gain = lr_eff * (1.0 - loss_f)

    update = []
    for x in vec:
        xf = _clamp(_safe_float(x), -1.0, 1.0)
        update.append(gain * (target - xf))
    return {"vector_update": update, "target": target, "gain": gain}


def apply_meta_policy_update(params: Mapping[str, Any], update: Mapping[str, Any]) -> dict[str, Any]:
    vec = params.get("vector", [])
    upd = update.get("vector_update", [])
    if not isinstance(vec, list):
        vec = []
    if not isinstance(upd, list):
        upd = []
    n = min(len(vec), len(upd))
    out = []
    for i in range(n):
        out.append(_clamp(_safe_float(vec[i]) + _safe_float(upd[i]), -1.0, 1.0))
    if len(vec) > n:
        out.extend([_clamp(_safe_float(v), -1.0, 1.0) for v in vec[n:]])

    norm = (sum((_safe_float(v) ** 2) for v in out) ** 0.5) if out else 0.0
    update_norm = (sum((_safe_float(v) ** 2) for v in upd[:n]) ** 0.5) if n else 0.0
    return {
        "meta_policy_vector_after_opt": out,
        "meta_policy_optimizer_update_norm": update_norm,
        "meta_policy_optimizer_param_norm": norm,
    }

