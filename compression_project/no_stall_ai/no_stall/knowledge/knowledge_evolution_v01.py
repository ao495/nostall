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


def extract_knowledge_signals_v01(
    history_rows: List[Dict[str, Any]],
    reinforce_summary: Dict[str, Any],
    trends: Dict[str, Any],
    variance: Dict[str, Any],
    structural: Dict[str, Any],
    meta_policy: Dict[str, Any],
    lookback: int = 10,
) -> Dict[str, float]:
    rows = history_rows[-lookback:] if lookback > 0 else history_rows
    n = max(len(rows), 1)

    repeated_mode_count = 0
    last_mode = None
    correction_count = 0
    for row in rows:
        plan = row.get("plan", {}) if isinstance(row.get("plan"), dict) else {}
        mode = str(plan.get("mode", "normal"))
        if mode == last_mode:
            repeated_mode_count += 1
        last_mode = mode
        corr = row.get("correction", {}) if isinstance(row.get("correction"), dict) else {}
        if bool(corr.get("triggered", False)):
            correction_count += 1

    redundancy_pressure = _clamp01(repeated_mode_count / float(n))
    correction_pressure = _clamp01(correction_count / float(n))
    c_index = _clamp01(_safe_float(reinforce_summary.get("latest_global_c_index", 0.0), 0.0))
    fallback_rate = _clamp01(_safe_float(reinforce_summary.get("fallback_rate", 0.0), 0.0))
    c_var = _safe_float(variance.get("c_index_var", 0.0), 0.0)
    fallback_var = _safe_float(variance.get("fallback_var", 0.0), 0.0)

    meta_weights = meta_policy.get("meta_policy", {}) if isinstance(meta_policy, dict) else {}
    exploration_weight = _clamp01(_safe_float(meta_weights.get("exploration_weight", 0.5), 0.5))
    stability_weight = _clamp01(_safe_float(meta_weights.get("stability_weight", 0.5), 0.5))

    structural_fitness = _clamp01(_safe_float(structural.get("fitness_score", 0.0), 0.0))
    structural_mode = str(structural.get("mode", "micro_tune"))

    novelty_pressure = _clamp01(
        exploration_weight * 0.7 + (0.3 if structural_mode == "expand_views" else 0.0)
    )
    coherence = _clamp01(c_index * 0.7 + structural_fitness * 0.3)
    stability = _clamp01(
        (1.0 - fallback_rate) * 0.45
        + (1.0 - _clamp01(c_var * 2.0)) * 0.35
        + (1.0 - _clamp01(fallback_var)) * 0.2
    )

    trend_penalty = 0.0
    if str(trends.get("c_index", "")) in {"down", "down_fast"}:
        trend_penalty += 0.15
    if str(trends.get("fallback", "")) in {"up", "up_fast"}:
        trend_penalty += 0.15
    if str(trends.get("dropped", "")) in {"up", "up_fast"}:
        trend_penalty += 0.1

    alignment = _clamp01(1.0 - abs(stability_weight - stability))

    return {
        "coherence": round(coherence, 6),
        "novelty_pressure": round(novelty_pressure, 6),
        "redundancy_pressure": round(redundancy_pressure, 6),
        "stability": round(stability, 6),
        "trend_penalty": round(_clamp01(trend_penalty), 6),
        "correction_pressure": round(correction_pressure, 6),
        "structural_fitness": round(structural_fitness, 6),
        "meta_alignment": round(alignment, 6),
    }


def build_knowledge_evolution_v01(signals: Dict[str, float]) -> Dict[str, Any]:
    fitness = (
        0.28 * _safe_float(signals.get("coherence", 0.0), 0.0)
        + 0.18 * _safe_float(signals.get("novelty_pressure", 0.0), 0.0)
        + 0.18 * (1.0 - _safe_float(signals.get("redundancy_pressure", 0.0), 0.0))
        + 0.16 * _safe_float(signals.get("stability", 0.0), 0.0)
        + 0.12 * _safe_float(signals.get("meta_alignment", 0.0), 0.0)
        + 0.08 * _safe_float(signals.get("structural_fitness", 0.0), 0.0)
        - 0.18 * _safe_float(signals.get("trend_penalty", 0.0), 0.0)
        - 0.15 * _safe_float(signals.get("correction_pressure", 0.0), 0.0)
    )
    fitness = _clamp01(fitness)

    mode = "consolidate_knowledge"
    reasons: List[str] = []
    mutations: List[str] = []
    modifiers: Dict[str, Any] = {}

    redundancy = _safe_float(signals.get("redundancy_pressure", 0.0), 0.0)
    coherence = _safe_float(signals.get("coherence", 0.0), 0.0)
    novelty = _safe_float(signals.get("novelty_pressure", 0.0), 0.0)
    correction_pressure = _safe_float(signals.get("correction_pressure", 0.0), 0.0)
    stability = _safe_float(signals.get("stability", 0.0), 0.0)

    if correction_pressure > 0.35 or coherence < 0.45:
        mode = "repair_knowledge"
        reasons.append("coherence_low_or_correction_high")
        mutations = [
            "prune_conflicted_concepts",
            "relink_core_relations",
            "tighten_concept_constraints",
        ]
        modifiers = {
            "knowledge_prune_conflicts": True,
            "knowledge_relink_core": True,
        }
    elif redundancy > 0.55:
        mode = "refine_concepts"
        reasons.append("redundancy_high")
        mutations = [
            "merge_duplicate_concepts",
            "normalize_alias_clusters",
            "reduce_redundant_paths",
        ]
        modifiers = {
            "knowledge_merge_duplicates": True,
            "knowledge_normalize_alias": True,
        }
    elif novelty > 0.65 and stability > 0.55:
        mode = "expand_concepts"
        reasons.append("novelty_pressure_high_and_stable")
        mutations = [
            "spawn_new_concept_nodes",
            "explore_new_relation_edges",
            "broaden_abstraction_frontier",
        ]
        modifiers = {
            "knowledge_spawn_nodes": True,
            "knowledge_expand_relations": True,
        }
    else:
        reasons.append("default_consolidation")
        mutations = [
            "strengthen_core_concepts",
            "compress_minor_variants",
        ]
        modifiers = {
            "knowledge_strengthen_core": True,
        }

    return {
        "mode": mode,
        "fitness_score": round(fitness, 6),
        "reason": reasons,
        "mutations": mutations,
        "selected_mutations": mutations[:2],
        "modifiers": modifiers,
        "knowledge_version": "v0.1",
    }


def apply_knowledge_safety_filter_v01(
    knowledge: Dict[str, Any],
    safe_mode: bool,
    correction_triggered: bool,
) -> Dict[str, Any]:
    result = dict(knowledge)
    safety = {
        "safe_mode": bool(safe_mode),
        "correction_triggered": bool(correction_triggered),
        "guarded": False,
        "guard_reason": [],
    }

    if safe_mode:
        result["mode"] = "hold_knowledge"
        result["selected_mutations"] = []
        result["modifiers"] = {"knowledge_hold": True}
        safety["guarded"] = True
        safety["guard_reason"].append("safe_mode_active")

    if correction_triggered and result.get("mode") == "expand_concepts":
        result["mode"] = "consolidate_knowledge"
        result["selected_mutations"] = ["strengthen_core_concepts"]
        result["modifiers"] = {"knowledge_strengthen_core": True}
        safety["guarded"] = True
        safety["guard_reason"].append("correction_guard")

    result["safety"] = safety
    return result

