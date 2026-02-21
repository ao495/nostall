from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from .attractor_predictor import predict_attractor_state
from .zero_api_core import run_zero_api_core


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _safe_str(v: Any, default: str = "") -> str:
    if v is None:
        return default
    return str(v)


def _matches_rule(rule_if: Dict[str, Any], row: Dict[str, Any]) -> bool:
    drift = _safe_float(row.get("drift"), 0.0)
    cost = _safe_float(row.get("cost"), 0.0)
    ambiguity = _safe_float(row.get("ambiguity"), 0.0)
    runtime_ms = _safe_float(row.get("runtime_ms"), 0.0)
    if "drift_gt" in rule_if and not (drift > _safe_float(rule_if.get("drift_gt"))):
        return False
    if "cost_gt" in rule_if and not (cost > _safe_float(rule_if.get("cost_gt"))):
        return False
    if "ambiguity_gt" in rule_if and not (ambiguity > _safe_float(rule_if.get("ambiguity_gt"))):
        return False
    if "runtime_ms_gt" in rule_if and not (runtime_ms > _safe_float(rule_if.get("runtime_ms_gt"))):
        return False
    return True


def _evaluate_rules(rules: List[Dict[str, Any]], row: Dict[str, Any]) -> Tuple[str, str]:
    for rule in rules:
        if not isinstance(rule, dict):
            continue
        cond = rule.get("if", {})
        action = rule.get("then", {})
        if not isinstance(cond, dict) or not isinstance(action, dict):
            continue
        if _matches_rule(cond, row):
            return _safe_str(action.get("next_mode"), "continue"), _safe_str(rule.get("id"), "matched_rule")
    return "continue", "default_rule"


def _law_bias(laws: Dict[str, Any]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for key, cfg in laws.items():
        if isinstance(cfg, dict):
            enabled = bool(cfg.get("enabled", True))
            weight = _safe_float(cfg.get("weight"), 0.0)
            out[key] = weight if enabled else 0.0
        else:
            out[key] = 0.0
    return out


def update_explore_stabilize_ratio(
    explore: float,
    stabilize: float,
    drift_avg_5: float,
    drift_target: float = 0.20,
) -> Tuple[float, float]:
    """C5-MVP update: adjust explore/stabilize ratio from 5-cycle drift average."""
    _ = stabilize  # derived value is always recomputed from explore
    # High drift -> reduce exploration, low drift -> increase exploration.
    explore_next = float(explore) + 0.1 * (float(drift_target) - float(drift_avg_5))
    explore_next = max(0.1, min(0.9, explore_next))
    stabilize_next = 1.0 - explore_next
    return explore_next, stabilize_next


def apply_attractor_feedback(
    state: Dict[str, Any],
    attractor_state: str,
    success_trend: float = 0.0,
    rule_update_intensity: float = 0.0,
) -> str:
    """Apply C7 attractor feedback to kernel state.

    Notes:
    - Kept deterministic and bounded for safety.
    - `success_trend` and `rule_update_intensity` are accepted to preserve
      forward-compatible signature for richer feedback policies.
    """
    _ = success_trend
    _ = rule_update_intensity
    laws = state.setdefault("laws", {})
    ratio = state.setdefault("explore_stabilize_ratio", {"explore": 0.5, "stabilize": 0.5})
    if attractor_state == "collapse":
        law = laws.setdefault("drift_correction_law", {"weight": 1.0, "enabled": True})
        law["weight"] = min(2.0, _safe_float(law.get("weight"), 1.0) + 0.05)
        return "boost_drift_correction_law"
    if attractor_state == "growth":
        law = laws.setdefault("consistency_law", {"weight": 1.0, "enabled": True})
        law["weight"] = min(2.0, _safe_float(law.get("weight"), 1.0) + 0.03)
        return "boost_consistency_law"
    if attractor_state == "exploration":
        ex = min(0.9, _safe_float(ratio.get("explore"), 0.5) + 0.05)
        ratio["explore"] = ex
        ratio["stabilize"] = 1.0 - ex
        return "raise_explore_ratio"
    # stability
    interval = int(_safe_float(state.get("law_update_interval"), 10))
    state["law_update_interval"] = min(20, interval + 2)
    return "increase_law_update_interval"


def _apply_attractor_feedback(state: Dict[str, Any], attractor_state: str) -> str:
    """Backward-compatible internal wrapper."""
    return apply_attractor_feedback(state, attractor_state)


def process_input(state: Dict[str, Any], row: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    xp = state.setdefault("xp_field", {})
    cycle_stats = xp.setdefault("cycle_stats", {})
    mode_usage = xp.setdefault("mode_usage", {})
    mini_success = xp.setdefault("mini_success_rate", {})
    drift_events = xp.setdefault("drift_events", [])
    law_activation = xp.setdefault("law_activation_stats", {})
    reward_mix = xp.setdefault("reward_detail_mix", {})

    accum = state.setdefault("_accumulators", {})
    reward_sum = accum.setdefault(
        "reward_detail_sum",
        {
            "success": 0.0,
            "goal_progress": 0.0,
            "goal_reached": 0.0,
            "runtime_eff": 0.0,
            "drift_penalty": 0.0,
            "failure_penalty": 0.0,
        },
    )

    cycle_stats["total_cycles"] = int(cycle_stats.get("total_cycles", 0) or 0) + 1
    total_cycles = cycle_stats["total_cycles"]
    score = _safe_float(row.get("score"), 0.0)
    drift = _safe_float(row.get("drift"), 0.0)
    runtime_ms = _safe_float(row.get("runtime_ms"), 0.0)
    mini_id = _safe_str(row.get("mini_id"), "unknown")
    mode_used = _safe_str(row.get("mode_used"), "unknown")
    success = bool(row.get("success", score >= 0.5))

    accum["score_sum"] = _safe_float(accum.get("score_sum"), 0.0) + score
    accum["drift_sum"] = _safe_float(accum.get("drift_sum"), 0.0) + drift
    accum["runtime_sum"] = _safe_float(accum.get("runtime_sum"), 0.0) + runtime_ms
    if success:
        accum["success_count"] = int(accum.get("success_count", 0) or 0) + 1

    cycle_stats["avg_score"] = accum["score_sum"] / total_cycles
    cycle_stats["avg_drift"] = accum["drift_sum"] / total_cycles
    cycle_stats["avg_runtime_ms"] = accum["runtime_sum"] / total_cycles
    cycle_stats["success_rate"] = int(accum.get("success_count", 0) or 0) / total_cycles

    mode_usage[mode_used] = int(mode_usage.get(mode_used, 0) or 0) + 1

    mini_row = mini_success.setdefault(mini_id, {"success": 0, "total": 0, "rate": 0.0})
    mini_row["total"] = int(mini_row.get("total", 0) or 0) + 1
    if success:
        mini_row["success"] = int(mini_row.get("success", 0) or 0) + 1
    mini_row["rate"] = mini_row["success"] / max(1, mini_row["total"])

    constraints = state.get("constraints", {})
    max_drift = _safe_float(constraints.get("max_drift"), 0.5)
    if drift > max_drift:
        drift_events.append(
            {
                "ts": row.get("timestamp") or datetime.now(timezone.utc).isoformat(),
                "cycle_id": row.get("cycle_id"),
                "mini_id": mini_id,
                "drift": drift,
                "reason": "max_drift_exceeded",
            }
        )
        if len(drift_events) > 200:
            del drift_events[:-200]

    law_hits = row.get("law_hits", {})
    if isinstance(law_hits, dict):
        for k, v in law_hits.items():
            if bool(v):
                law_activation[k] = int(law_activation.get(k, 0) or 0) + 1

    detail = row.get("reward_detail", {})
    if not isinstance(detail, dict):
        detail = {}
    keys = ["success", "goal_progress", "goal_reached", "runtime_eff", "drift_penalty", "failure_penalty"]
    for k in keys:
        reward_sum[k] = _safe_float(reward_sum.get(k), 0.0) + _safe_float(detail.get(k), 0.0)
        reward_mix[k] = reward_sum[k] / total_cycles

    next_mode, rule_id = _evaluate_rules(state.get("rules", []), row)
    forbidden = set(_safe_str(x) for x in constraints.get("forbidden_modes", []) if _safe_str(x))
    if next_mode in forbidden:
        next_mode = "continue"
        rule_id = "forbidden_mode_fallback"

    max_runtime_ms = _safe_float(constraints.get("max_runtime_ms"), 20000)
    runtime_over = runtime_ms > max_runtime_ms
    stabilizer_enabled = runtime_over or (drift > max_drift)
    if runtime_over:
        next_mode = "early_stop"
        rule_id = "runtime_guard"

    ratio = state.setdefault(
        "explore_stabilize_ratio",
        {"explore": 0.5, "stabilize": 0.5},
    )
    drift_avg_5 = _safe_float(row.get("drift_avg_5"), cycle_stats.get("avg_drift", 0.0))
    explore_next, stabilize_next = update_explore_stabilize_ratio(
        _safe_float(ratio.get("explore"), 0.5),
        _safe_float(ratio.get("stabilize"), 0.5),
        drift_avg_5,
        0.20,
    )
    ratio["explore"] = explore_next
    ratio["stabilize"] = stabilize_next

    attractor = state.setdefault(
        "attractor_forecast",
        {"last_state": "stability", "last_feedback": "", "history": []},
    )
    success_trend = _safe_float(row.get("success_trend"), 0.0)
    rule_update_intensity = _safe_float(row.get("rule_update_intensity"), 0.0)
    attractor_state = predict_attractor_state(
        drift_avg_5=drift_avg_5,
        explore_ratio=explore_next,
        success_trend=success_trend,
        rule_update_intensity=rule_update_intensity,
    )
    total_cycles = int(cycle_stats.get("total_cycles", 0) or 0)
    interval = max(1, int(_safe_float(row.get("attractor_feedback_interval"), 3)))
    feedback = ""
    if total_cycles % interval == 0:
        feedback = apply_attractor_feedback(
            state,
            attractor_state,
            success_trend=success_trend,
            rule_update_intensity=rule_update_intensity,
        )
        # Keep ratio coherent if exploration feedback changed it.
        ratio["explore"] = max(0.1, min(0.9, _safe_float(ratio.get("explore"), explore_next)))
        ratio["stabilize"] = 1.0 - ratio["explore"]

    attractor["last_state"] = attractor_state
    attractor["last_feedback"] = feedback
    history = attractor.setdefault("history", [])
    if not isinstance(history, list):
        history = []
        attractor["history"] = history
    history.append(
        {
            "ts": row.get("timestamp") or datetime.now(timezone.utc).isoformat(),
            "cycle_id": _safe_str(row.get("cycle_id"), ""),
            "state": attractor_state,
            "feedback": feedback,
            "drift_avg_5": drift_avg_5,
            "explore_ratio": _safe_float(ratio.get("explore"), 0.5),
            "success_trend": success_trend,
            "rule_update_intensity": rule_update_intensity,
        }
    )
    if len(history) > 200:
        del history[:-200]

    output = {
        "cycle_id": _safe_str(row.get("cycle_id"), ""),
        "next_mode": next_mode,
        "rule": rule_id,
        "constraints": constraints,
        "law_bias": _law_bias(state.get("laws", {})),
        "target_depth": max(1, int(_safe_float(constraints.get("max_depth"), 8)) - (2 if stabilizer_enabled else 0)),
        "stabilizer": {
            "enabled": stabilizer_enabled,
            "max_retries": 1 if stabilizer_enabled else 0,
            "fallback_mode": "stabilize" if stabilizer_enabled else "continue",
        },
        "explore_stabilize_ratio": {
            "explore": _safe_float(ratio.get("explore"), explore_next),
            "stabilize": _safe_float(ratio.get("stabilize"), stabilize_next),
            "drift_avg_5": drift_avg_5,
            "drift_target": 0.20,
        },
        "attractor_forecast": {
            "state": attractor_state,
            "feedback": feedback,
            "interval": interval,
        },
    }

    # A-phase: append Zero-API core recommendation without changing kernel decision.
    zero_api = run_zero_api_core(state, row)
    zero_selection = zero_api.get("selection", {}) if isinstance(zero_api, dict) else {}
    zero_next_mode = _safe_str((zero_selection or {}).get("next_mode"), "continue")
    kernel_next_mode = _safe_str(output.get("next_mode"), "continue")
    mode_match = kernel_next_mode == zero_next_mode
    divergence_tag = "match" if mode_match else f"{kernel_next_mode}_vs_{zero_next_mode}"

    output["zero_api_core"] = {
        "next_mode": zero_next_mode,
        "confidence": _safe_float((zero_selection or {}).get("confidence"), 0.0),
        "law_core": zero_api.get("law_core", {}) if isinstance(zero_api, dict) else {},
        "perspectives": zero_api.get("perspectives", {}) if isinstance(zero_api, dict) else {},
        "constraints": zero_api.get("constraints_snapshot", {}) if isinstance(zero_api, dict) else {},
    }
    output["zero_api_comparison"] = {
        "match": mode_match,
        "kernel_next_mode": kernel_next_mode,
        "zero_api_next_mode": zero_next_mode,
        "divergence_tag": divergence_tag,
    }

    # Keep lightweight match stats in state for later dashboards.
    zero_stats = xp.setdefault("zero_api_stats", {"total": 0, "match": 0, "match_rate": 0.0})
    zero_stats["total"] = int(zero_stats.get("total", 0) or 0) + 1
    if mode_match:
        zero_stats["match"] = int(zero_stats.get("match", 0) or 0) + 1
    zero_stats["match_rate"] = _safe_float(zero_stats.get("match", 0), 0.0) / max(
        1, _safe_float(zero_stats.get("total", 1), 1.0)
    )

    return state, output
