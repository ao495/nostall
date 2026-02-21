from __future__ import annotations

from typing import Any


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(value)))


def compute_cross_xp_influence(meta_policy_phase: str, drift: float, stability: float) -> float:
    """Compute tiny raw cross influence from meta-policy state."""
    phase = str(meta_policy_phase or "").strip().lower()
    phase_term = 0.5
    if "converg" in phase:
        phase_term = 0.75
    elif "adapt" in phase:
        phase_term = 0.6
    elif "turb" in phase:
        phase_term = 0.35

    drift_term = 1.0 - _clamp(abs(_safe_float(drift)), 0.0, 1.0)
    stability_term = _clamp(_safe_float(stability), 0.0, 1.0)

    raw = (0.5 * stability_term) + (0.3 * phase_term) + (0.2 * drift_term)
    return _clamp(raw, 0.0, 1.0)


def gate_cross_influence(xp_stability_index: float) -> float:
    """Gate raw influence using XP stability; keep effect in tiny [0.005, 0.02]."""
    s = _clamp(_safe_float(xp_stability_index), 0.0, 1.0)
    return _clamp(0.005 + (0.015 * s), 0.005, 0.02)


def apply_cross_influence_to_xp(alpha: float, decay: float, boost: float, cross: float) -> dict[str, float]:
    """Apply tiny cross influence to XP alpha/decay/boost values."""
    c = _clamp(_safe_float(cross), 0.0, 0.02)
    a = _safe_float(alpha) * (1.0 + 0.5 * c)
    d = _safe_float(decay) * (1.0 - 0.35 * c)
    b = _safe_float(boost) * (1.0 + 0.75 * c)
    return {
        "alpha": _clamp(a, 0.0, 1.0),
        "decay": _clamp(d, 0.0, 1.0),
        "boost": _clamp(b, -0.5, 0.5),
    }
