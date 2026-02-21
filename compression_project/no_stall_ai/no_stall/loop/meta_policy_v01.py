from __future__ import annotations

from typing import Any, Dict, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def extract_meta_signals(history_rows: List[Dict[str, Any]], lookback: int = 10) -> Dict[str, float]:
    rows = history_rows[-lookback:] if lookback > 0 else history_rows
    if not rows:
        return {
            "exploration_bias": 0.0,
            "consolidation_bias": 0.0,
            "stability_bias": 0.0,
            "reconstruction_bias": 0.0,
            "policy_volatility": 0.0,
            "correction_frequency": 0.0,
        }

    strategy_counts = {"expansion": 0, "consolidation": 0, "stabilization": 0, "reconstruction": 0}
    plan_scores: List[float] = []
    correction_count = 0

    for r in rows:
        evo = r.get("evolution", {}) if isinstance(r.get("evolution"), dict) else {}
        mode = str(evo.get("mode", "stabilization"))
        if mode in strategy_counts:
            strategy_counts[mode] += 1
        plan_scores.append(_safe_float(r.get("plan_score", 0.0), 0.0))
        corr = r.get("correction", {}) if isinstance(r.get("correction"), dict) else {}
        if bool(corr.get("triggered", False)):
            correction_count += 1

    n = float(len(rows))
    mean = sum(plan_scores) / max(len(plan_scores), 1)
    var = sum((x - mean) ** 2 for x in plan_scores) / max(len(plan_scores), 1)

    return {
        "exploration_bias": strategy_counts["expansion"] / n,
        "consolidation_bias": strategy_counts["consolidation"] / n,
        "stability_bias": strategy_counts["stabilization"] / n,
        "reconstruction_bias": strategy_counts["reconstruction"] / n,
        "policy_volatility": var**0.5,
        "correction_frequency": correction_count / n,
    }


def build_meta_policy_v01(signals: Dict[str, float]) -> Dict[str, Any]:
    exploration_weight = max(0.1, min(0.9, 0.5 + (0.5 - signals["stability_bias"]) * 0.4))
    stability_weight = max(
        0.1,
        min(0.9, 0.5 + (signals["policy_volatility"] + signals["correction_frequency"]) * 0.5),
    )
    consolidation_weight = max(0.1, min(0.9, 0.4 + signals["reconstruction_bias"] * 0.6))
    risk_weight = max(
        0.1,
        min(0.9, 0.5 + signals["exploration_bias"] * 0.3 - signals["stability_bias"] * 0.2),
    )

    reasons: List[str] = []
    if signals["stability_bias"] > 0.6:
        reasons.append("stability_bias_high")
    if signals["exploration_bias"] < 0.2:
        reasons.append("low_exploration_streak")
    if signals["correction_frequency"] > 0.3:
        reasons.append("correction_frequency_high")
    if not reasons:
        reasons.append("balanced")

    return {
        "meta_policy": {
            "exploration_weight": round(exploration_weight, 4),
            "stability_weight": round(stability_weight, 4),
            "risk_weight": round(risk_weight, 4),
            "consolidation_weight": round(consolidation_weight, 4),
        },
        "meta_policy_version": "v0.1",
        "meta_policy_reason": reasons,
        "signals": {k: round(v, 4) for k, v in signals.items()},
    }


def apply_meta_policy_to_decisions(
    plan: Dict[str, Any],
    correction: Dict[str, Any],
    evolution: Dict[str, Any],
    meta_policy: Dict[str, Any],
) -> Dict[str, Any]:
    weights = meta_policy.get("meta_policy", {}) if isinstance(meta_policy, dict) else {}
    ew = _safe_float(weights.get("exploration_weight", 0.5), 0.5)
    sw = _safe_float(weights.get("stability_weight", 0.5), 0.5)
    rw = _safe_float(weights.get("risk_weight", 0.5), 0.5)

    adjusted_plan = dict(plan)
    adjusted_evolution = dict(evolution)
    adjusted_correction = dict(correction)

    if sw > 0.7 and adjusted_plan.get("mode") == "risk_taking":
        adjusted_plan["mode"] = "normal"
        adjusted_plan["meta_adjusted"] = True
        adjusted_plan["meta_reason"] = "stability_weight_high"

    if ew > 0.7 and adjusted_evolution.get("mode") == "stabilization":
        adjusted_evolution["mode"] = "expansion"
        adjusted_evolution["meta_adjusted"] = True
        adjusted_evolution["meta_reason"] = "exploration_weight_high"

    if rw < 0.3:
        adjusted_correction["meta_guard"] = "low_risk_weight"

    return {
        "plan": adjusted_plan,
        "correction": adjusted_correction,
        "evolution": adjusted_evolution,
    }
