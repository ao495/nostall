from __future__ import annotations

from no_stall_ai.no_stall.knowledge.knowledge_evolution_v01 import (
    apply_knowledge_safety_filter_v01,
    build_knowledge_evolution_v01,
    extract_knowledge_signals_v01,
)


def test_extract_knowledge_signals_basic() -> None:
    history_rows = [
        {"plan": {"mode": "normal"}, "correction": {"triggered": False}},
        {"plan": {"mode": "normal"}, "correction": {"triggered": True}},
        {"plan": {"mode": "risk_taking"}, "correction": {"triggered": False}},
    ]
    reinforce = {"latest_global_c_index": 0.73, "fallback_rate": 0.08}
    trends = {"c_index": "up", "fallback": "flat", "dropped": "flat"}
    variance = {"c_index_var": 0.02, "fallback_var": 0.01}
    structural = {"mode": "expand_views", "fitness_score": 0.81}
    meta_policy = {"meta_policy": {"exploration_weight": 0.62, "stability_weight": 0.54}}

    signals = extract_knowledge_signals_v01(
        history_rows=history_rows,
        reinforce_summary=reinforce,
        trends=trends,
        variance=variance,
        structural=structural,
        meta_policy=meta_policy,
        lookback=10,
    )
    assert 0.0 <= signals["coherence"] <= 1.0
    assert 0.0 <= signals["stability"] <= 1.0
    assert 0.0 <= signals["novelty_pressure"] <= 1.0


def test_build_knowledge_evolution_refine_path() -> None:
    signals = {
        "coherence": 0.7,
        "novelty_pressure": 0.35,
        "redundancy_pressure": 0.8,
        "stability": 0.7,
        "trend_penalty": 0.0,
        "correction_pressure": 0.1,
        "structural_fitness": 0.75,
        "meta_alignment": 0.88,
    }
    knowledge = build_knowledge_evolution_v01(signals)
    assert knowledge["mode"] == "refine_concepts"
    assert knowledge["knowledge_version"] == "v0.1"
    assert "merge_duplicate_concepts" in knowledge["mutations"]


def test_knowledge_safety_filter_holds_on_safe_mode() -> None:
    base = {
        "mode": "expand_concepts",
        "fitness_score": 0.83,
        "selected_mutations": ["spawn_new_concept_nodes"],
        "modifiers": {"knowledge_spawn_nodes": True},
        "knowledge_version": "v0.1",
    }
    guarded = apply_knowledge_safety_filter_v01(
        knowledge=base,
        safe_mode=True,
        correction_triggered=False,
    )
    assert guarded["mode"] == "hold_knowledge"
    assert guarded["safety"]["guarded"] is True
    assert "safe_mode_active" in guarded["safety"]["guard_reason"]

