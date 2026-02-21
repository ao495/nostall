from __future__ import annotations

from typing import Any, Mapping
import math


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _stability_state_score(state: str) -> float:
    s = str(state or "").strip()
    if s == "Stable":
        return 1.0
    if s == "Mild-drift":
        return 0.6
    if s == "High-drift":
        return 0.2
    return 0.5


def compute_convergence_index(
    optimizer_stability_state: str,
    meta_policy_stability_index: float,
    meta_policy_drift: float,
    w1: float = 0.5,
    w2: float = 0.4,
    w3: float = 0.3,
) -> float:
    st = _stability_state_score(optimizer_stability_state)
    mp = _clamp(float(meta_policy_stability_index), 0.0, 1.0)
    dr = _clamp(abs(float(meta_policy_drift)), 0.0, 1.0)
    z = (float(w1) * st) + (float(w2) * mp) - (float(w3) * dr)
    return _clamp(1.0 / (1.0 + math.exp(-z)), 0.0, 1.0)


def classify_convergence_index(index: float) -> str:
    x = _clamp(float(index), 0.0, 1.0)
    if x >= 0.75:
        return "Stable"
    if x >= 0.50:
        return "Mild"
    return "Drift"


def apply_convergence_correction(
    effective_lr: float,
    momentum: float,
    decay: float,
    convergence_index: float,
) -> dict[str, float]:
    c = _clamp(float(convergence_index), 0.0, 1.0)
    lr_new = float(effective_lr) * (1.0 - (0.2 * (1.0 - c)))
    momentum_new = float(momentum) * (1.0 - (0.1 * (1.0 - c)))
    decay_new = float(decay) * (1.0 + (0.1 * (1.0 - c)))
    return {
        "effective_lr_v1_3": _clamp(lr_new, 0.0, 1.0),
        "momentum_v1_3": _clamp(momentum_new, 0.0, 1.0),
        "decay_v1_3": _clamp(decay_new, 0.0, 1.5),
    }


def convergence_payload(
    *,
    optimizer_stability_state: str,
    meta_policy_stability_index: float,
    meta_policy_drift: float,
    effective_lr: float,
    momentum: float,
    decay: float,
) -> Mapping[str, Any]:
    idx = compute_convergence_index(
        optimizer_stability_state=optimizer_stability_state,
        meta_policy_stability_index=meta_policy_stability_index,
        meta_policy_drift=meta_policy_drift,
    )
    cls = classify_convergence_index(idx)
    corrected = apply_convergence_correction(
        effective_lr=effective_lr,
        momentum=momentum,
        decay=decay,
        convergence_index=idx,
    )
    correction_factor = _clamp(1.0 - (0.05 * (1.0 - idx)), 0.90, 1.0)
    return {
        "meta_policy_convergence_index": float(idx),
        "meta_policy_convergence_class": cls,
        "optimizer_convergence_correction": float(correction_factor),
        **corrected,
    }


__all__ = [
    "apply_convergence_correction",
    "classify_convergence_index",
    "compute_convergence_index",
    "convergence_payload",
]

