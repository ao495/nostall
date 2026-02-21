from __future__ import annotations

from typing import Any, Dict, List


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def _recent_rows(history_rows: List[Dict[str, Any]], lookback: int) -> List[Dict[str, Any]]:
    if lookback <= 0:
        return []
    if len(history_rows) <= lookback:
        return history_rows
    return history_rows[-lookback:]


def extract_structural_signals_v01(
    history_rows: List[Dict[str, Any]],
    explore_summary: Dict[str, Any],
    reinforce_summary: Dict[str, Any],
    trends: Dict[str, Any],
    variance: Dict[str, Any],
    meta_policy: Dict[str, Any],
    lookback: int = 8,
) -> Dict[str, float]:
    rows = _recent_rows(history_rows, lookback)

    views_count = max(_safe_int(explore_summary.get("views_count", 0), 0), 1)
    dropped_views = _safe_int(explore_summary.get("dropped_views_count", 0), 0)
    fallback_rate = _safe_float(reinforce_summary.get("fallback_rate", 0.0), 0.0)
    c_index = _safe_float(reinforce_summary.get("latest_global_c_index", 0.0), 0.0)

    correction_count = 0
    for row in rows:
        correction = row.get("correction", {})
        if isinstance(correction, dict) and bool(correction.get("triggered", False)):
            correction_count += 1
    correction_pressure = correction_count / max(len(rows), 1)

    c_index_var = _safe_float(variance.get("c_index_var", 0.0), 0.0)
    fallback_var = _safe_float(variance.get("fallback_var", 0.0), 0.0)
    dropped_var = _safe_float(variance.get("dropped_var", 0.0), 0.0)
    volatility = _clamp01(min(1.0, c_index_var * 2.0 + fallback_var + dropped_var / 10.0))

    trend_penalty = 0.0
    if str(trends.get("c_index", "")) in {"down", "down_fast"}:
        trend_penalty += 0.15
    if str(trends.get("fallback", "")) in {"up", "up_fast"}:
        trend_penalty += 0.15
    if str(trends.get("dropped", "")) in {"up", "up_fast"}:
        trend_penalty += 0.1

    view_utilization = _clamp01(1.0 - (dropped_views / views_count))
    fuse_efficiency = _clamp01(1.0 - fallback_rate)
    correction_resilience = _clamp01(1.0 - correction_pressure)

    weights = meta_policy.get("meta_policy", {}) if isinstance(meta_policy, dict) else {}
    ew = _safe_float(weights.get("exploration_weight", 0.5), 0.5)
    sw = _safe_float(weights.get("stability_weight", 0.5), 0.5)
    alignment = _clamp01(1.0 - abs(ew - sw))

    return {
        "view_utilization": round(view_utilization, 6),
        "fuse_efficiency": round(fuse_efficiency, 6),
        "c_index": round(_clamp01(c_index), 6),
        "correction_resilience": round(correction_resilience, 6),
        "policy_alignment": round(alignment, 6),
        "volatility": round(volatility, 6),
        "trend_penalty": round(_clamp01(trend_penalty), 6),
        "correction_pressure": round(_clamp01(correction_pressure), 6),
    }


def build_structural_evolution_v01(signals: Dict[str, float]) -> Dict[str, Any]:
    fitness = (
        0.25 * _safe_float(signals.get("view_utilization", 0.0), 0.0)
        + 0.2 * _safe_float(signals.get("fuse_efficiency", 0.0), 0.0)
        + 0.25 * _safe_float(signals.get("c_index", 0.0), 0.0)
        + 0.15 * _safe_float(signals.get("correction_resilience", 0.0), 0.0)
        + 0.15 * _safe_float(signals.get("policy_alignment", 0.0), 0.0)
        - 0.2 * _safe_float(signals.get("volatility", 0.0), 0.0)
        - 0.2 * _safe_float(signals.get("trend_penalty", 0.0), 0.0)
    )
    fitness = _clamp01(fitness)

    mode = "micro_tune"
    reasons: List[str] = []
    candidates: List[str] = []
    modifiers: Dict[str, Any] = {}

    if _safe_float(signals.get("correction_pressure", 0.0), 0.0) > 0.35 or _safe_float(
        signals.get("volatility", 0.0), 0.0
    ) > 0.55:
        mode = "rebuild"
        reasons.append("correction_or_volatility_high")
        candidates = ["reset_view_weights", "rebuild_structural_edges", "reseed_fuse_paths"]
        modifiers = {
            "structural_reset": True,
            "rebuild_structural_edges": True,
            "fuse_reseed": True,
        }
    elif _safe_float(signals.get("fuse_efficiency", 0.0), 0.0) < 0.55 or _safe_float(
        signals.get("view_utilization", 0.0), 0.0
    ) < 0.6:
        mode = "rewire"
        reasons.append("efficiency_or_utilization_low")
        candidates = ["rebalance_view_weights", "tighten_fuse_threshold", "promote_stable_views"]
        modifiers = {
            "rebalance_view_weights": True,
            "tighten_fuse_threshold": True,
        }
    elif fitness > 0.72 and _safe_float(signals.get("volatility", 0.0), 0.0) < 0.3:
        mode = "expand_views"
        reasons.append("fitness_high_and_stable")
        candidates = ["enable_new_views", "increase_parallel_depth", "broaden_counterexample_scan"]
        modifiers = {
            "enable_new_views": True,
            "increase_parallel_depth": True,
        }
    else:
        reasons.append("default_micro_tune")
        candidates = ["minor_weight_shift", "keep_topology"]
        modifiers = {
            "minor_weight_shift": True,
        }

    return {
        "mode": mode,
        "fitness_score": round(fitness, 6),
        "reason": reasons,
        "mutation_candidates": candidates,
        "selected_mutations": candidates[:2],
        "modifiers": modifiers,
        "structural_version": "v0.1",
    }


def apply_structural_safety_filter_v01(
    structural: Dict[str, Any],
    safe_mode: bool,
    fallback_used: bool,
) -> Dict[str, Any]:
    result = dict(structural)
    guard = {
        "safe_mode": bool(safe_mode),
        "fallback_used": bool(fallback_used),
        "guarded": False,
        "guard_reason": [],
    }

    if safe_mode:
        result["mode"] = "hold"
        result["selected_mutations"] = []
        result["modifiers"] = {"hold_structure": True}
        guard["guarded"] = True
        guard["guard_reason"].append("safe_mode_active")

    if fallback_used and result.get("mode") == "expand_views":
        result["mode"] = "micro_tune"
        result["selected_mutations"] = ["minor_weight_shift"]
        result["modifiers"] = {"minor_weight_shift": True}
        guard["guarded"] = True
        guard["guard_reason"].append("fallback_guard")

    result["safety"] = guard
    return result

