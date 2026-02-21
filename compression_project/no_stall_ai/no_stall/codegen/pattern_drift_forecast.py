from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def compute_pattern_drift(
    history: Sequence[Mapping[str, Any]],
    window: int = 10,
) -> Dict[str, float]:
    """
    Compute per-pattern drift using normalized mean difference between
    recent and past windows.
    """
    rows = [dict(h) for h in history if isinstance(h, Mapping)]
    if not rows:
        return {}

    w = max(2, int(window))
    half = max(1, w // 2)
    by_pattern: Dict[str, List[float]] = {}
    for row in rows:
        pattern_id = str(row.get("pattern_id") or "")
        if not pattern_id:
            continue
        score = _safe_float(row.get("stability_score"))
        by_pattern.setdefault(pattern_id, []).append(score)

    out: Dict[str, float] = {}
    for pattern_id, values in by_pattern.items():
        if len(values) < 2:
            out[pattern_id] = 0.0
            continue
        recent = values[-half:]
        past = values[-(2 * half) : -half] if len(values) >= (2 * half) else values[:-half]
        if not past:
            out[pattern_id] = 0.0
            continue
        mean_recent = sum(recent) / len(recent)
        mean_past = sum(past) / len(past)
        drift = (mean_recent - mean_past) / (1.0 + abs(mean_past))
        out[pattern_id] = float(drift)
    return out


def forecast_stability(
    history: Sequence[Mapping[str, Any]],
    horizon: int = 5,
) -> float:
    """
    Lightweight forecast in [0,1] based on latest score, temporal trend, and drift trend.
    """
    rows = [dict(h) for h in history if isinstance(h, Mapping)]
    if not rows:
        return 0.0

    h = max(2, int(horizon))
    tail = rows[-h:]
    latest = tail[-1]
    latest_stability = _safe_float(latest.get("stability_score"))

    temporal_series = [_safe_float(r.get("temporal_weight")) for r in tail]
    if len(temporal_series) >= 2:
        temporal_slope = (temporal_series[-1] - temporal_series[0]) / max(1, len(temporal_series) - 1)
    else:
        temporal_slope = 0.0
    temporal_trend = _clamp01(0.5 + temporal_slope)

    drift_series = [_safe_float(r.get("drift")) for r in tail]
    drift_mean = sum(drift_series) / len(drift_series) if drift_series else 0.0
    drift_trend = _clamp01(0.5 + drift_mean)

    forecast = (0.5 * _clamp01(latest_stability)) + (0.3 * temporal_trend) + (0.2 * drift_trend)
    return _clamp01(forecast)
