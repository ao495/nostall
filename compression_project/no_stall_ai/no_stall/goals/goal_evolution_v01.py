from __future__ import annotations

from typing import Any, Dict, List


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def extract_goal_signals_v01(
    history_rows: List[Dict[str, Any]],
    reinforce_summary: Dict[str, Any],
    meta_policy: Dict[str, Any],
    structural: Dict[str, Any],
    knowledge: Dict[str, Any],
    evolution: Dict[str, Any],
    lookback: int = 12,
) -> Dict[str, float]:
    rows = history_rows[-lookback:] if lookback > 0 else history_rows
    n = max(len(rows), 1)

    correction_count = 0
    risk_count = 0
    for row in rows:
        correction = row.get("correction", {}) if isinstance(row.get("correction"), dict) else {}
        if bool(correction.get("triggered", False)):
            correction_count += 1
        plan = row.get("plan", {}) if isinstance(row.get("plan"), dict) else {}
        if str(plan.get("mode", "")) == "risk_taking":
            risk_count += 1

    correction_frequency = _clamp01(correction_count / float(n))
    risk_streak = _clamp01(risk_count / float(n))

    c_index = _clamp01(_safe_float(reinforce_summary.get("latest_global_c_index", 0.0), 0.0))
    fallback_rate = _clamp01(_safe_float(reinforce_summary.get("fallback_rate", 0.0), 0.0))
    structural_fitness = _clamp01(_safe_float(structural.get("fitness_score", 0.0), 0.0))
    knowledge_fitness = _clamp01(_safe_float(knowledge.get("fitness_score", 0.0), 0.0))
    strategy_score = _clamp01(_safe_float(evolution.get("strategy_score", 0.0), 0.0))

    meta_weights = meta_policy.get("meta_policy", {}) if isinstance(meta_policy, dict) else {}
    exploration_weight = _clamp01(_safe_float(meta_weights.get("exploration_weight", 0.5), 0.5))
    stability_weight = _clamp01(_safe_float(meta_weights.get("stability_weight", 0.5), 0.5))

    growth_pressure = _clamp01((c_index * 0.35) + (strategy_score * 0.25) + (exploration_weight * 0.4))
    stability_pressure = _clamp01(
        ((1.0 - fallback_rate) * 0.35) + (stability_weight * 0.35) + (structural_fitness * 0.3)
    )
    coherence_pressure = _clamp01((knowledge_fitness * 0.6) + (structural_fitness * 0.4))
    reconstruction_pressure = _clamp01((correction_frequency * 0.6) + ((1.0 - c_index) * 0.4))

    return {
        "growth_pressure": round(growth_pressure, 6),
        "stability_pressure": round(stability_pressure, 6),
        "coherence_pressure": round(coherence_pressure, 6),
        "reconstruction_pressure": round(reconstruction_pressure, 6),
        "correction_frequency": round(correction_frequency, 6),
        "risk_streak": round(risk_streak, 6),
        "c_index": round(c_index, 6),
        "fallback_rate": round(fallback_rate, 6),
        "structural_fitness": round(structural_fitness, 6),
        "knowledge_fitness": round(knowledge_fitness, 6),
    }


def propose_goal_mutations_v01(signals: Dict[str, float]) -> List[Dict[str, Any]]:
    growth = _safe_float(signals.get("growth_pressure", 0.0), 0.0)
    stability = _safe_float(signals.get("stability_pressure", 0.0), 0.0)
    coherence = _safe_float(signals.get("coherence_pressure", 0.0), 0.0)
    reconstruction = _safe_float(signals.get("reconstruction_pressure", 0.0), 0.0)
    correction_freq = _safe_float(signals.get("correction_frequency", 0.0), 0.0)
    risk_streak = _safe_float(signals.get("risk_streak", 0.0), 0.0)
    
    # --- Drift Forecast 入力 (optional) ---
    df = signals.get("drift_forecast", {}) if isinstance(signals.get("drift_forecast", {}), dict) else {}
    forecast_drift = None
    try:
        forecast_drift = float(df.get("forecast_drift", df.get("forecast", float('nan'))))
    except Exception:
        forecast_drift = None
    risk_level = str(df.get("risk_level", "")).lower() if isinstance(df.get("risk_level", ""), str) else ""
    recommended_mode = str(df.get("recommended_mode", "")).lower() if isinstance(df.get("recommended_mode", ""), str) else ""
    recommended_heal_factor = _safe_float(df.get("recommended_heal_factor", 1.0), 1.0)

    proposals: List[Dict[str, Any]] = []
    proposals.append(
        {
            "mode": "stabilize_goal",
            "fitness": _clamp01((stability * 0.6) + ((1.0 - correction_freq) * 0.4)),
            "reason": ["stability_priority"],
            "goal": "maximize_stability_coherence",
        }
    )
    proposals.append(
        {
            "mode": "expand_goal",
            "fitness": _clamp01((growth * 0.6) + (coherence * 0.2) + ((1.0 - correction_freq) * 0.2)),
            "reason": ["growth_signal_high"],
            "goal": "expand_knowledge_exploration_frontier",
        }
    )
    proposals.append(
        {
            "mode": "refine_goal",
            "fitness": _clamp01((coherence * 0.5) + (stability * 0.3) + ((1.0 - risk_streak) * 0.2)),
            "reason": ["coherence_alignment"],
            "goal": "refine_conceptual_consistency",
        }
    )
    proposals.append(
        {
            "mode": "reconstruct_goal",
            "fitness": _clamp01((reconstruction * 0.7) + (correction_freq * 0.3)),
            "reason": ["correction_or_reconstruction_pressure"],
            "goal": "reconstruct_goal_basis",
        }
    )

    # --- Forecast による v0.1 の補正ロジック ---
    if forecast_drift is not None and not (forecast_drift != forecast_drift):
        # 高ドリフト予測時は保守性を高め、拡張を抑える
        if forecast_drift > 0.35:
            for p in proposals:
                if p.get("mode") == "stabilize_goal":
                    p["fitness"] = _clamp01(p.get("fitness", 0.0) * 1.25 + 0.03)
                if p.get("mode") == "expand_goal":
                    p["fitness"] = _clamp01(p.get("fitness", 0.0) * 0.7)
        # 低ドリフト予測時は拡張を促進
        elif forecast_drift < 0.15:
            for p in proposals:
                if p.get("mode") == "expand_goal":
                    p["fitness"] = _clamp01(p.get("fitness", 0.0) * 1.25 + 0.02)

    # recommended_mode があれば軽くバイアスをかける
    if recommended_mode:
        if recommended_mode == "rigid":
            for p in proposals:
                if p.get("mode") == "stabilize_goal":
                    p["fitness"] = _clamp01(p.get("fitness", 0.0) + 0.08)
        if recommended_mode == "exploration" or recommended_mode == "explore":
            for p in proposals:
                if p.get("mode") == "expand_goal":
                    p["fitness"] = _clamp01(p.get("fitness", 0.0) + 0.08)
    return proposals


def select_goal_mutation_v01(proposals: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not proposals:
        return {
            "mode": "stabilize_goal",
            "fitness": 0.0,
            "reason": ["no_proposals"],
            "goal": "maintain_current_goal",
            "version": "v0.1",
        }
    best = max(proposals, key=lambda x: _safe_float(x.get("fitness", 0.0), 0.0))
    return {
        "mode": str(best.get("mode", "stabilize_goal")),
        "fitness": round(_clamp01(_safe_float(best.get("fitness", 0.0), 0.0)), 6),
        "reason": best.get("reason", []) if isinstance(best.get("reason"), list) else [],
        "goal": str(best.get("goal", "maintain_current_goal")),
        "version": "v0.1",
    }


def build_goal_evolution_v01(signals: Dict[str, float]) -> Dict[str, Any]:
    proposals = propose_goal_mutations_v01(signals)
    selected = select_goal_mutation_v01(proposals)
    return {
        "mode": selected["mode"],
        "fitness_score": selected["fitness"],
        "goal": selected["goal"],
        "reason": selected["reason"],
        "proposals": proposals,
        "selected_proposal": selected,
        "drift_forecast": signals.get("drift_forecast", {}) if isinstance(signals.get("drift_forecast", {}), dict) else {},
        "goal_version": "v0.1",
    }


def apply_goal_safety_filter_v01(
    goal: Dict[str, Any],
    safe_mode: bool,
    correction_triggered: bool,
) -> Dict[str, Any]:
    result = dict(goal)
    safety = {
        "safe_mode": bool(safe_mode),
        "correction_triggered": bool(correction_triggered),
        "guarded": False,
        "guard_reason": [],
    }

    if safe_mode:
        result["mode"] = "hold_goal"
        result["goal"] = "maintain_current_goal"
        result["reason"] = ["safe_mode_active"]
        safety["guarded"] = True
        safety["guard_reason"].append("safe_mode_active")

    if correction_triggered and result.get("mode") == "expand_goal":
        result["mode"] = "stabilize_goal"
        result["goal"] = "maximize_stability_coherence"
        result["reason"] = ["correction_guard"]
        safety["guarded"] = True
        safety["guard_reason"].append("correction_guard")

    result["safety"] = safety
    return result

