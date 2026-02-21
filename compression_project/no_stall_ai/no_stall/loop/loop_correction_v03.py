from __future__ import annotations

from typing import Any, Dict, Iterable, List, Tuple


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _last_n(rows: List[Dict[str, Any]], n: int) -> List[Dict[str, Any]]:
    if n <= 0:
        return []
    return rows[-n:] if len(rows) > n else rows


def _extract_plan_mode(row: Dict[str, Any]) -> str:
    plan = row.get("plan", {})
    if isinstance(plan, dict):
        mode = plan.get("mode")
        if isinstance(mode, str):
            return mode
    return ""


def _extract_cindex(row: Dict[str, Any]) -> float:
    reinforce = row.get("reinforce", {})
    if isinstance(reinforce, dict):
        return _safe_float(reinforce.get("latest_global_c_index", 0.0), 0.0)
    return 0.0


def _is_strictly_desc(values: Iterable[float], eps: float = 0.01) -> bool:
    values = list(values)
    if len(values) < 2:
        return False
    for i in range(1, len(values)):
        if not (values[i] < values[i - 1] - eps):
            return False
    return True


def detect_correction_trigger(
    history_rows: List[Dict[str, Any]],
    trends: Dict[str, str],
    variance: Dict[str, float],
) -> Tuple[bool, List[str]]:
    reasons: List[str] = []
    recent = _last_n(history_rows, 3)
    recent_cindex = [_extract_cindex(row) for row in recent]
    if len(recent_cindex) == 3 and _is_strictly_desc(recent_cindex, eps=0.01):
        reasons.append("c_index_down_streak")

    c_var = _safe_float(variance.get("c_index_var", 0.0), 0.0)
    fallback_var = _safe_float(variance.get("fallback_var", 0.0), 0.0)
    dropped_var = _safe_float(variance.get("dropped_var", 0.0), 0.0)
    if c_var > 0.12 or fallback_var > 0.08 or dropped_var > 1.5:
        reasons.append("variance_spike")

    fallback_up = trends.get("fallback") in {"up", "up_fast"}
    dropped_up = trends.get("dropped") in {"up", "up_fast"}
    if fallback_up and dropped_up:
        reasons.append("fallback_dropped_sync_up")

    recent_modes = [_extract_plan_mode(row) for row in recent]
    if len(recent_modes) == 3 and all(mode == "conservative" for mode in recent_modes):
        reasons.append("conservative_bias_streak")

    return (len(reasons) > 0), reasons


def generate_correction_plan(trigger_reasons: List[str]) -> Dict[str, Any]:
    actions = [
        "rebuild_views_minimal",
        "reduce_fuse_threshold",
        "lower_drift_sensitivity",
    ]
    if "conservative_bias_streak" in trigger_reasons:
        actions.append("restore_risk_balance")
    return {
        "mode": "recalibrate",
        "reason": trigger_reasons if trigger_reasons else ["correction_triggered"],
        "actions": actions,
        "policy_version": "v0.3",
    }


def apply_correction_modifiers(trigger_reasons: List[str]) -> Dict[str, Any]:
    return {
        "boost_counterexample": True,
        "boost_drift_probe": True,
        "constraint_hard_weight": "high",
        "reset_fuse_history": True,
        "trigger_reasons": trigger_reasons,
    }


def summarize_correction_effect(
    before: Dict[str, Any],
    after: Dict[str, Any],
) -> Dict[str, float]:
    before_c = _safe_float(before.get("latest_global_c_index", 0.0), 0.0)
    after_c = _safe_float(after.get("latest_global_c_index", 0.0), 0.0)
    before_f = _safe_float(before.get("fallback_rate", 0.0), 0.0)
    after_f = _safe_float(after.get("fallback_rate", 0.0), 0.0)
    return {
        "post_cindex": after_c,
        "post_fallback": after_f,
        "delta_cindex": round(after_c - before_c, 6),
        "delta_fallback": round(after_f - before_f, 6),
    }
