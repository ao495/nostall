from __future__ import annotations

from typing import Any, Mapping


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def compute_global_stability(signals: Mapping[str, Any]) -> float:
    """
    Compute a single global stability index from E5/E6 stability signals.
    """
    fusion_stability_index = _clamp01(_safe_float(signals.get("fusion_stability_index"), 0.0))
    temporal_weight_stability = _clamp01(_safe_float(signals.get("temporal_weight_stability"), 0.0))
    drift_volatility = _clamp01(_safe_float(signals.get("drift_volatility"), 0.0))
    forecast_stability = _clamp01(_safe_float(signals.get("forecast_stability"), 0.0))

    global_stability = (
        0.35 * fusion_stability_index
        + 0.25 * temporal_weight_stability
        + 0.20 * (1.0 - drift_volatility)
        + 0.20 * forecast_stability
    )
    return _clamp01(global_stability)


def classify_global_stability(global_stability: float) -> str:
    score = _clamp01(global_stability)
    if score >= 0.75:
        return "Stable"
    if score >= 0.50:
        return "Moderate"
    return "Cautious"

