from __future__ import annotations

from typing import Any, Dict, List


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _last_n(rows: List[Dict[str, Any]], n: int) -> List[Dict[str, Any]]:
    if n <= 0:
        return []
    return rows[-n:] if len(rows) > n else rows


def _extract_cindex(row: Dict[str, Any]) -> float:
    reinforce = row.get("reinforce", {})
    if isinstance(reinforce, dict):
        return _safe_float(reinforce.get("latest_global_c_index", 0.0), 0.0)
    return 0.0


def _extract_fallback(row: Dict[str, Any]) -> float:
    reinforce = row.get("reinforce", {})
    if isinstance(reinforce, dict):
        return _safe_float(reinforce.get("fallback_rate", 0.0), 0.0)
    return 0.0


def _extract_dropped(row: Dict[str, Any]) -> float:
    explore = row.get("explore", {})
    if isinstance(explore, dict):
        return _safe_float(explore.get("dropped_views_count", 0.0), 0.0)
    return 0.0


def _extract_correction_triggered(row: Dict[str, Any]) -> bool:
    correction = row.get("correction", {})
    if isinstance(correction, dict):
        return bool(correction.get("triggered", False))
    return False


def _strategy_modifiers(mode: str) -> Dict[str, Any]:
    if mode == "expansion":
        return {
            "boost_new_views": True,
            "increase_counterexample_depth": False,
            "increase_drift_probe": False,
        }
    if mode == "consolidation":
        return {
            "lower_new_view_rate": True,
            "strengthen_fuse_priority": True,
        }
    if mode == "reconstruction":
        return {
            "reset_view_weights": True,
            "rebuild_order_of_views": True,
        }
    return {
        "bias_toward_high_cindex_views": True,
        "limit_parallel_variance": True,
    }


def select_evolution_strategy_v04(
    history_rows: List[Dict[str, Any]],
    trends: Dict[str, str],
    variance: Dict[str, float],
    current_reinforce: Dict[str, Any],
) -> Dict[str, Any]:
    recent = _last_n(history_rows, 7)
    c_values = [_extract_cindex(row) for row in recent]
    fallback_values = [_extract_fallback(row) for row in recent]
    dropped_values = [_extract_dropped(row) for row in recent]
    correction_count = sum(1 for row in _last_n(history_rows, 5) if _extract_correction_triggered(row))
    reasons: List[str] = []

    c_slope = 0.0
    if len(c_values) >= 2:
        c_slope = c_values[-1] - c_values[0]
    fallback_avg = sum(fallback_values) / len(fallback_values) if fallback_values else 0.0
    dropped_avg = sum(dropped_values) / len(dropped_values) if dropped_values else 0.0

    c_var = _safe_float(variance.get("c_index_var", 0.0), 0.0)
    fallback_var = _safe_float(variance.get("fallback_var", 0.0), 0.0)
    dropped_var = _safe_float(variance.get("dropped_var", 0.0), 0.0)
    current_c = _safe_float(current_reinforce.get("latest_global_c_index", 0.0), 0.0)

    mode = "expansion"
    score = 0.5

    if correction_count >= 2:
        mode = "reconstruction"
        score = min(1.0, 0.65 + 0.1 * correction_count)
        reasons.append("correction_frequency_high")
    elif c_var > 0.12 or fallback_var > 0.08 or dropped_var > 1.5:
        mode = "stabilization"
        score = min(1.0, 0.7 + 0.4 * max(c_var, fallback_var, dropped_var / 10.0))
        reasons.append("variance_high")
    elif trends.get("fallback") in {"up", "up_fast"} or trends.get("dropped") in {"up", "up_fast"}:
        mode = "consolidation"
        score = min(1.0, 0.6 + fallback_avg * 0.4 + min(dropped_avg, 3.0) * 0.05)
        reasons.append("fallback_or_dropped_up")
    elif c_slope > 0.08 and current_c >= 0.6:
        mode = "expansion"
        score = min(1.0, 0.7 + c_slope * 0.8)
        reasons.append("c_index_long_up")
    else:
        mode = "stabilization"
        score = 0.55
        reasons.append("default_stabilize")

    return {
        "mode": mode,
        "reason": reasons,
        "strategy_score": round(score, 6),
        "modifiers": _strategy_modifiers(mode),
        "evolution_version": "v0.4",
        "signals": {
            "c_index_slope": round(c_slope, 6),
            "correction_count_last5": correction_count,
            "fallback_avg": round(fallback_avg, 6),
            "dropped_avg": round(dropped_avg, 6),
            "c_index_var": round(c_var, 6),
            "fallback_var": round(fallback_var, 6),
            "dropped_var": round(dropped_var, 6),
        },
    }
