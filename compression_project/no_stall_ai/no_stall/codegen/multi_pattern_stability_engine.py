from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence
import json
from no_stall_ai.no_stall.codegen.pattern_temporal_weight import (
    compute_pattern_temporal_weight as _compute_pattern_temporal_weight,
    load_recent_pattern_history as _load_recent_pattern_history,
)
from no_stall_ai.no_stall.codegen.pattern_drift_forecast import (
    compute_pattern_drift as _compute_pattern_drift,
    forecast_stability as _forecast_stability,
)


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def compute_stable_patterns(
    clusters: Sequence[Mapping[str, Any]],
    transitions: Sequence[Mapping[str, Any]],
    stability_index: float,
    success_series: Sequence[float] | None = None,
    top_n: int = 3,
) -> Dict[str, Any]:
    """
    Build top stable fusion patterns from E5 outputs.
    """
    c_rows = [dict(c) for c in clusters if isinstance(c, Mapping)]
    if not c_rows:
        return {"stable_patterns": []}

    max_density = max([_safe_float(c.get("density")) for c in c_rows] + [1.0])
    success_smoothness = 0.5
    s = [float(x) for x in (success_series or [])]
    if len(s) >= 2:
        diffs = [abs(s[i] - s[i - 1]) for i in range(1, len(s))]
        avg_diff = sum(diffs) / len(diffs) if diffs else 0.0
        success_smoothness = _clamp01(1.0 - min(1.0, avg_diff / 0.20))

    t_rows = [dict(t) for t in transitions if isinstance(t, Mapping)]
    stable_patterns: List[Dict[str, Any]] = []
    for c in c_rows:
        cluster_id = str(c.get("cluster_id") or "")
        modes = [str(x) for x in (c.get("dominant_modes") or []) if str(x)]
        causes = [str(x) for x in (c.get("dominant_causes") or []) if str(x)]
        density_norm = _safe_float(c.get("density")) / max_density if max_density > 0 else 0.0

        hits = 0.0
        for t in t_rows:
            after = str(t.get("after") or "")
            parts = after.split("|", 2)
            mode = parts[0] if len(parts) > 0 else ""
            cause = parts[1] if len(parts) > 1 else ""
            if (mode in modes) or (cause in causes):
                hits += 1.0
        transition_consistency = (hits / len(t_rows)) if t_rows else 0.0
        stability_score = (
            (0.4 * _clamp01(density_norm))
            + (0.3 * _clamp01(transition_consistency))
            + (0.3 * _clamp01(stability_index))
        )
        pattern_id = f"p_{cluster_id}" if cluster_id else "p_unknown"
        stable_patterns.append(
            {
                "pattern_id": pattern_id,
                "modes": modes,
                "causes": causes,
                "cluster_ref": cluster_id,
                "transition_support": _clamp01(transition_consistency),
                "stability_score": _clamp01(stability_score),
                "success_smoothness": _clamp01(success_smoothness),
            }
        )

    stable_patterns.sort(
        key=lambda p: (_safe_float(p.get("stability_score")), _safe_float(p.get("transition_support"))),
        reverse=True,
    )
    selected = stable_patterns[: max(1, int(top_n))]
    history = load_recent_pattern_history(log_root="nostall_os/parallel_logs", max_items=40)
    drift_map = _compute_pattern_drift(history, window=10)
    for p in selected:
        pid = str(p.get("pattern_id") or "")
        p_history = [h for h in history if str(h.get("pattern_id") or "") == pid]
        temporal = _compute_pattern_temporal_weight(p_history) if p_history else 0.0
        p_drift = float(drift_map.get(pid, 0.0))
        p_hist_for_forecast = []
        for h in p_history[-10:]:
            row = dict(h)
            row["temporal_weight"] = temporal
            row["drift"] = p_drift
            p_hist_for_forecast.append(row)
        p_forecast = _forecast_stability(p_hist_for_forecast, horizon=5) if p_hist_for_forecast else 0.0
        p["drift"] = p_drift
        p["forecast"] = p_forecast
    return {"stable_patterns": selected}


def compute_pattern_prior(stable_patterns: Sequence[Mapping[str, Any]]) -> float:
    """Compute a tiny normalized prior from top stable pattern."""
    rows = [dict(p) for p in stable_patterns if isinstance(p, Mapping)]
    if not rows:
        return 0.0
    top = rows[0]
    prior = (0.6 * _safe_float(top.get("stability_score"))) + (0.4 * _safe_float(top.get("transition_support")))
    return prior / (1.0 + prior)


def compute_pattern_temporal_weight(history: Sequence[Mapping[str, Any]]) -> float:
    return _compute_pattern_temporal_weight(history)


def load_recent_pattern_history(
    log_root: str | Path = "nostall_os/parallel_logs",
    max_items: int = 30,
) -> List[Dict[str, Any]]:
    return _load_recent_pattern_history(log_root=log_root, max_items=max_items)
