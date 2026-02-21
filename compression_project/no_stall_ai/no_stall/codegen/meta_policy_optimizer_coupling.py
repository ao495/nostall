from __future__ import annotations

from typing import Any, Mapping


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def select_optimizer_mode(meta_policy_phase: str, optimizer_stability_state: str = "") -> dict[str, float | str]:
    phase = str(meta_policy_phase or "")
    state = str(optimizer_stability_state or "")
    # Prefer safety if optimizer already reports high drift.
    if state == "High-drift" or phase == "Turbulent":
        return {"mode": "lr_hard_clamp", "lr_factor": 0.70, "beta_factor": 0.98, "decay_factor": 1.02}
    if phase == "Adaptive Expansion":
        return {"mode": "momentum_boost", "lr_factor": 1.05, "beta_factor": 1.03, "decay_factor": 0.99}
    if phase == "Converging":
        return {"mode": "adam_like", "lr_factor": 1.00, "beta_factor": 1.00, "decay_factor": 1.00}
    return {"mode": "decay_boost", "lr_factor": 0.92, "beta_factor": 1.00, "decay_factor": 1.03}


def compute_optimizer_direction_bias(fingerprint: list[float] | list[int] | None) -> float:
    if not fingerprint:
        return 0.0
    vals = [float(v) for v in fingerprint[:8]]
    if not vals:
        return 0.0
    # Lightweight fixed mask: promotes stable positive dimensions and dampens negative spread.
    mask = [1.0, 0.6, 0.3, -0.3, -0.6, 0.4, -0.2, 0.2]
    score = 0.0
    for i, v in enumerate(vals):
        score += v * mask[i]
    norm = score / max(1.0, float(len(vals)))
    return _clamp(norm, -0.05, 0.05)


def compute_optimizer_coupling_effect(
    meta_policy_phase: str,
    fingerprint: list[float] | list[int] | None,
    optimizer_metrics: Mapping[str, Any],
) -> dict[str, float | str]:
    mode_meta = select_optimizer_mode(
        meta_policy_phase=meta_policy_phase,
        optimizer_stability_state=str(optimizer_metrics.get("optimizer_stability_state") or ""),
    )
    direction_bias = compute_optimizer_direction_bias(fingerprint)
    lr = _safe_float(optimizer_metrics.get("effective_lr")) or 0.0
    lr_norm = _clamp(lr / 0.03, 0.0, 1.5)
    base = ((float(mode_meta["lr_factor"]) - 1.0) * 0.5) + direction_bias + ((lr_norm - 1.0) * 0.1)
    coupling_effect = _clamp(base, -0.02, 0.02)
    return {
        "optimizer_mode": str(mode_meta["mode"]),
        "optimizer_mode_lr_factor": float(mode_meta["lr_factor"]),
        "optimizer_mode_beta_factor": float(mode_meta["beta_factor"]),
        "optimizer_mode_decay_factor": float(mode_meta["decay_factor"]),
        "optimizer_direction_bias": float(direction_bias),
        "optimizer_coupling_effect": float(coupling_effect),
    }


def feed_back_optimizer_effect_to_meta_policy(stability_score: float, coupling_effect: float) -> float:
    s = _clamp(float(stability_score), 0.0, 1.0)
    c = _clamp(float(coupling_effect), -1.0, 1.0)
    return _clamp(s * (1.0 + (0.02 * c)), 0.0, 1.0)


def optimizer_coupling_payload(
    meta_policy_phase: str,
    fingerprint: list[float] | list[int] | None,
    optimizer_metrics: Mapping[str, Any],
    stability_score: float,
) -> dict[str, float | str]:
    effect = compute_optimizer_coupling_effect(meta_policy_phase, fingerprint, optimizer_metrics)
    adjusted_stability = feed_back_optimizer_effect_to_meta_policy(
        stability_score=stability_score,
        coupling_effect=float(effect.get("optimizer_coupling_effect", 0.0)),
    )
    return {
        **effect,
        "meta_policy_stability_feedback": float(adjusted_stability),
    }


__all__ = [
    "compute_optimizer_coupling_effect",
    "compute_optimizer_direction_bias",
    "feed_back_optimizer_effect_to_meta_policy",
    "optimizer_coupling_payload",
    "select_optimizer_mode",
]

