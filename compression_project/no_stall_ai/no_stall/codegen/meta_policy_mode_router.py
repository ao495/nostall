from __future__ import annotations

import math
from typing import Any

from no_stall_ai.no_stall.map_kernel import get_latest_kernel_bias

KERNEL_BIAS_WEIGHT = 0.25

def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def _sanitize_kernel_bias_map(bias_map: dict[str, Any]) -> dict[str, float]:
    cleaned: dict[str, float] = {}
    for key, raw in (bias_map or {}).items():
        val = _safe_float(raw)
        if math.isnan(val) or math.isinf(val):
            continue
        cleaned[str(key)] = val
    return cleaned


def compute_kernel_mode_bias() -> float:
    """Project kernel law-bias map into tiny scalar mode bias."""
    try:
        raw_map = get_latest_kernel_bias()
    except Exception:
        raw_map = {}
    bias_map = _sanitize_kernel_bias_map(raw_map if isinstance(raw_map, dict) else {})
    if not bias_map:
        return 0.0
    values = list(bias_map.values())
    abs_max = max(abs(v) for v in values) if values else 0.0
    if abs_max <= 0.0:
        return 0.0
    norm_avg = sum(v / abs_max for v in values) / len(values)
    # keep kernel effect intentionally tiny and safe
    return _clamp(norm_avg * 0.01, -0.01, 0.01)


def compute_mode_bias_from_coherence(coherence_state: str) -> float:
    state = str(coherence_state or "").strip().lower()
    if state == "coherent":
        return 0.003
    if state == "mixed":
        return 0.0
    if state == "divergent":
        return -0.003
    return 0.0


def compute_mode_bias_from_self_audit(self_audit_state: str) -> float:
    state = str(self_audit_state or "").strip()
    if state == "Overfit_policy":
        return -0.002
    if state == "Underfit_policy":
        return 0.003
    if state == "Exploration_bias":
        return -0.001
    if state == "Stability_bias":
        return 0.002
    if state == "Balanced_policy":
        return 0.001
    return 0.0


def combine_mode_bias(
    base_mode_bias: float,
    coherence_bias: float,
    self_audit_bias: float,
    kernel_bias: float = 0.0,
) -> float:
    return _clamp(
        _safe_float(base_mode_bias)
        + _safe_float(coherence_bias)
        + _safe_float(self_audit_bias)
        + (_safe_float(kernel_bias) * KERNEL_BIAS_WEIGHT),
        0.0,
        0.05,
    )


def compute_mode_bias(
    meta_policy_regime: str,
    transition_phase: str,
    stability_score: float,
    *,
    coherence_state: str = "",
    self_audit_state: str = "",
) -> float:
    """Compute tiny mode bias [0.0, 0.05] from meta-policy regime/phase/stability."""
    regime = str(meta_policy_regime or "").strip().lower()
    phase = str(transition_phase or "").strip().lower()
    stability = _clamp(_safe_float(stability_score), 0.0, 1.0)

    base = 0.0
    if regime == "stable":
        base = 0.010
    elif regime == "adaptive":
        base = 0.018
    elif regime == "unstable":
        base = 0.026
    else:
        base = 0.014

    if "adaptive" in phase:
        base += 0.006
    elif "turbulent" in phase:
        base += 0.010
    elif "converging" in phase:
        base -= 0.003

    # High stability favors smaller intervention, low stability favors larger intervention.
    scaled = base * (1.2 - 0.4 * stability)
    coherence_bias = compute_mode_bias_from_coherence(coherence_state)
    self_audit_bias = compute_mode_bias_from_self_audit(self_audit_state)
    kernel_bias = compute_kernel_mode_bias()
    return combine_mode_bias(scaled, coherence_bias, self_audit_bias, kernel_bias=kernel_bias)


def route_mode_bias_to_step_mode(base_mode: str, mode_bias: float) -> dict[str, Any]:
    """Map mode bias to lightweight mode-control knobs."""
    mode = str(base_mode or "default")
    b = _clamp(_safe_float(mode_bias), 0.0, 0.05)

    retry_boost = _clamp(b * 10.0, 0.0, 0.5)
    explore_boost = _clamp(b * 6.0, 0.0, 0.3)
    depth_boost = _clamp(b * 4.0, 0.0, 0.2)

    adjusted = mode
    if b >= 0.03:
        adjusted = f"{mode}:adaptive"
    elif b >= 0.015:
        adjusted = f"{mode}:balanced"

    return {
        "mode_after_meta_policy": adjusted,
        "retry_boost": retry_boost,
        "explore_boost": explore_boost,
        "depth_boost": depth_boost,
    }
