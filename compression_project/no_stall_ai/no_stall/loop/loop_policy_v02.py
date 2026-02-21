from __future__ import annotations

from typing import Any, Dict, List, Tuple


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _window(values: List[float], max_rows: int = 5) -> List[float]:
    return values[-max_rows:] if len(values) > max_rows else values


def _trend_label(values: List[float], eps: float = 0.02, fast_eps: float = 0.15) -> str:
    if len(values) < 2:
        return "flat"
    delta = values[-1] - values[0]
    if delta > fast_eps:
        return "up_fast"
    if delta > eps:
        return "up"
    if delta < -fast_eps:
        return "down_fast"
    if delta < -eps:
        return "down"
    return "flat"


def _variance(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    mean = sum(values) / len(values)
    return sum((x - mean) ** 2 for x in values) / len(values)


def extract_loop_trends(history_rows: List[Dict[str, Any]], max_rows: int = 5) -> Dict[str, str]:
    c_index_values: List[float] = []
    fallback_values: List[float] = []
    dropped_values: List[float] = []
    for row in history_rows:
        if not isinstance(row, dict):
            continue
        reinforce = row.get("reinforce", {})
        explore = row.get("explore", {})
        c_index_values.append(_safe_float(reinforce.get("latest_global_c_index", 0.0), 0.0))
        fallback_values.append(_safe_float(reinforce.get("fallback_rate", 0.0), 0.0))
        dropped_values.append(_safe_float(explore.get("dropped_views_count", 0.0), 0.0))

    c_index_values = _window(c_index_values, max_rows=max_rows)
    fallback_values = _window(fallback_values, max_rows=max_rows)
    dropped_values = _window(dropped_values, max_rows=max_rows)
    return {
        "c_index": _trend_label(c_index_values, eps=0.02, fast_eps=0.12),
        "fallback": _trend_label(fallback_values, eps=0.03, fast_eps=0.10),
        "dropped": _trend_label(dropped_values, eps=1.0, fast_eps=2.0),
    }


def extract_loop_variance(history_rows: List[Dict[str, Any]], max_rows: int = 5) -> Dict[str, float]:
    c_index_values: List[float] = []
    fallback_values: List[float] = []
    dropped_values: List[float] = []
    for row in history_rows:
        if not isinstance(row, dict):
            continue
        reinforce = row.get("reinforce", {})
        explore = row.get("explore", {})
        c_index_values.append(_safe_float(reinforce.get("latest_global_c_index", 0.0), 0.0))
        fallback_values.append(_safe_float(reinforce.get("fallback_rate", 0.0), 0.0))
        dropped_values.append(_safe_float(explore.get("dropped_views_count", 0.0), 0.0))

    c_index_values = _window(c_index_values, max_rows=max_rows)
    fallback_values = _window(fallback_values, max_rows=max_rows)
    dropped_values = _window(dropped_values, max_rows=max_rows)
    return {
        "c_index_var": _variance(c_index_values),
        "fallback_var": _variance(fallback_values),
        "dropped_var": _variance(dropped_values),
    }


def generate_next_plan_v02(
    reinforce_summary: Dict[str, Any], trends: Dict[str, str], variance: Dict[str, float]
) -> Tuple[Dict[str, Any], float]:
    c_idx = _safe_float(reinforce_summary.get("latest_global_c_index", 0.0), 0.0)
    fallback_rate = _safe_float(reinforce_summary.get("fallback_rate", 0.0), 0.0)

    risk_score = 0.0
    conservative_score = 0.0
    reasons: List[str] = []

    if trends.get("c_index") in {"up", "up_fast"}:
        risk_score += 2.0
        reasons.append("c_index_up")
    if trends.get("fallback") in {"down", "down_fast", "flat"}:
        risk_score += 1.0
        reasons.append("fallback_stable")
    if trends.get("dropped") in {"down", "flat"}:
        risk_score += 1.0
        reasons.append("dropped_not_increasing")

    if trends.get("c_index") in {"down", "down_fast"}:
        conservative_score += 2.0
        reasons.append("c_index_down")
    if trends.get("fallback") in {"up", "up_fast"}:
        conservative_score += 2.0
        reasons.append("fallback_up")
    if trends.get("dropped") in {"up", "up_fast"}:
        conservative_score += 1.0
        reasons.append("dropped_up")
    if _safe_float(variance.get("c_index_var", 0.0), 0.0) > 0.12:
        conservative_score += 2.0
        reasons.append("c_index_high_variance")
    if _safe_float(variance.get("fallback_var", 0.0), 0.0) > 0.08:
        conservative_score += 1.0
        reasons.append("fallback_high_variance")

    mode = "normal"
    if trends.get("fallback") == "up_fast":
        mode = "rebuild_views"
        reasons.append("fallback_up_fast")
    elif trends.get("dropped") == "up_fast":
        mode = "adjust_fuse"
        reasons.append("dropped_up_fast")
    elif c_idx < 0.4:
        mode = "rebuild_views"
        reasons.append("low_cindex")
    elif fallback_rate > 0.5:
        mode = "conservative"
        reasons.append("high_fallback")
    elif conservative_score >= risk_score + 1.0:
        mode = "conservative"
    elif risk_score >= conservative_score + 1.0:
        mode = "risk_taking"

    plan_score = round(risk_score - conservative_score, 4)
    plan = {
        "mode": mode,
        "reason": reasons if reasons else ["stable"],
        "policy_version": "v0.2",
    }
    return plan, plan_score


def evaluate_safe_mode_v02(reinforce_summary: Dict[str, Any], trends: Dict[str, str], variance: Dict[str, float]) -> bool:
    fallback_rate = _safe_float(reinforce_summary.get("fallback_rate", 0.0), 0.0)
    latest_cindex = _safe_float(reinforce_summary.get("latest_global_c_index", 0.0), 0.0)
    c_var = _safe_float(variance.get("c_index_var", 0.0), 0.0)
    return (
        fallback_rate > 0.7
        or latest_cindex < 0.25
        or c_var > 0.12
        or trends.get("fallback") == "up_fast"
    )

