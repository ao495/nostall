from __future__ import annotations

from typing import Any, Dict, List, Tuple


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def build_perspective_set(row: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Build externalized perspective basis for zero-API reasoning."""
    drift = _clip(_safe_float(row.get("drift"), 0.0), 0.0, 1.0)
    cost = _clip(_safe_float(row.get("cost"), 0.0), 0.0, 1.0)
    ambiguity = _clip(_safe_float(row.get("ambiguity"), 0.0), 0.0, 1.0)
    score = _clip(_safe_float(row.get("score"), 0.0), 0.0, 1.0)
    success_trend = _clip(_safe_float(row.get("success_trend"), 0.0), -1.0, 1.0)
    goal_distance = _clip(_safe_float(row.get("goal_distance"), 0.5), 0.0, 1.0)
    depth_hint = _clip(_safe_float(row.get("target_depth_hint"), 0.5), 0.0, 1.0)

    return {
        "cause": {
            "drift": drift,
            "cost": cost,
            "ambiguity": ambiguity,
        },
        "structure": {
            "goal_distance": goal_distance,
            "depth_hint": depth_hint,
        },
        "mode": {
            "score": score,
            "success_trend": success_trend,
        },
        "reward": {
            "score": score,
            "success_trend": success_trend,
            "goal_progress": 1.0 - goal_distance,
        },
    }


def compute_law_core(
    laws: Dict[str, Any],
    perspectives: Dict[str, Dict[str, float]],
) -> Dict[str, float]:
    """Compute deterministic law-core contributions without LLM/API calls."""
    drift_w = _safe_float((laws.get("drift_correction_law") or {}).get("weight"), 1.0)
    consistency_w = _safe_float((laws.get("consistency_law") or {}).get("weight"), 1.0)
    attractor_w = _safe_float((laws.get("future_attractor_law") or {}).get("weight"), 1.0)
    cost_w = _safe_float((laws.get("cost_efficiency_law") or {}).get("weight"), 1.0)

    drift = perspectives["cause"]["drift"]
    ambiguity = perspectives["cause"]["ambiguity"]
    goal_distance = perspectives["structure"]["goal_distance"]
    score = perspectives["mode"]["score"]
    success_trend = perspectives["mode"]["success_trend"]
    cost = perspectives["cause"]["cost"]

    drift_term = (1.0 - drift) * drift_w
    consistency_term = _clip((score + (success_trend + 1.0) * 0.5) * 0.5, 0.0, 1.0) * consistency_w
    goal_term = (1.0 - goal_distance) * attractor_w
    efficiency_term = (1.0 - cost) * cost_w
    ambiguity_penalty = ambiguity * 0.4

    denom = max(1e-6, drift_w + consistency_w + attractor_w + cost_w)
    total = _clip((drift_term + consistency_term + goal_term + efficiency_term) / denom - ambiguity_penalty, 0.0, 1.0)

    return {
        "drift_term": drift_term,
        "consistency_term": consistency_term,
        "goal_term": goal_term,
        "efficiency_term": efficiency_term,
        "ambiguity_penalty": ambiguity_penalty,
        "total_score": total,
    }


def apply_constraint_field(
    constraints: Dict[str, Any],
    next_mode: str,
    row: Dict[str, Any],
) -> Tuple[str, int, List[str]]:
    """Validate selected mode/depth against hard constraints."""
    reasons: List[str] = []
    max_depth = int(_safe_float(constraints.get("max_depth"), 8))
    max_drift = _safe_float(constraints.get("max_drift"), 0.5)
    max_runtime = _safe_float(constraints.get("max_runtime_ms"), 20000.0)
    forbidden = {str(x) for x in constraints.get("forbidden_modes", [])}

    drift = _safe_float(row.get("drift"), 0.0)
    runtime_ms = _safe_float(row.get("runtime_ms"), 0.0)
    target_depth = int(_safe_float(row.get("target_depth_hint"), max_depth))
    target_depth = max(1, min(max_depth, target_depth))

    if runtime_ms > max_runtime:
        next_mode = "early_stop"
        reasons.append("runtime_guard")
    if drift > max_drift and next_mode not in {"early_stop"}:
        next_mode = "stabilize"
        reasons.append("drift_guard")
        target_depth = max(1, target_depth - 2)
    if next_mode in forbidden:
        next_mode = "continue"
        reasons.append("forbidden_mode_fallback")

    return next_mode, target_depth, reasons


def select_next_state(
    row: Dict[str, Any],
    law_core: Dict[str, float],
    constraints: Dict[str, Any],
    explore_ratio: float,
) -> Dict[str, Any]:
    """Deterministic selection rule for zero-API kernel."""
    drift = _clip(_safe_float(row.get("drift"), 0.0), 0.0, 1.0)
    ambiguity = _clip(_safe_float(row.get("ambiguity"), 0.0), 0.0, 1.0)
    goal_distance = _clip(_safe_float(row.get("goal_distance"), 0.5), 0.0, 1.0)
    total = _clip(_safe_float(law_core.get("total_score"), 0.0), 0.0, 1.0)
    explore = _clip(_safe_float(explore_ratio, 0.5), 0.0, 1.0)

    if drift > _safe_float(constraints.get("max_drift"), 0.5) or ambiguity > 0.8:
        mode = "stabilize"
        reason = "high_drift_or_ambiguity"
    elif goal_distance < 0.2 and total >= 0.6:
        mode = "converge"
        reason = "goal_close_and_high_confidence"
    elif total < 0.4 and explore >= 0.5:
        mode = "exploration"
        reason = "low_confidence_need_exploration"
    else:
        mode = "continue"
        reason = "balanced_path"

    mode, target_depth, guard_reasons = apply_constraint_field(constraints, mode, row)
    confidence = _clip(total - (0.2 if mode == "exploration" else 0.0), 0.0, 1.0)
    return {
        "next_mode": mode,
        "target_depth": target_depth,
        "confidence": confidence,
        "reason": reason,
        "guard_reasons": guard_reasons,
    }


def run_zero_api_core(state: Dict[str, Any], row: Dict[str, Any]) -> Dict[str, Any]:
    """
    Zero-API core prototype:
    Law Core + Constraint Field + Perspective Set + Selection Rule.
    """
    laws = state.get("laws", {}) if isinstance(state, dict) else {}
    constraints = state.get("constraints", {}) if isinstance(state, dict) else {}
    ratio = state.get("explore_stabilize_ratio", {}) if isinstance(state, dict) else {}
    explore_ratio = _safe_float((ratio or {}).get("explore"), 0.5)

    perspectives = build_perspective_set(row)
    law_core = compute_law_core(laws, perspectives)
    selected = select_next_state(row, law_core, constraints, explore_ratio)

    return {
        "kernel_type": "zero_api_core_mvp",
        "perspectives": perspectives,
        "law_core": law_core,
        "selection": selected,
        "constraints_snapshot": constraints,
        "explore_ratio": explore_ratio,
    }

