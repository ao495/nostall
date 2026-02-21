from __future__ import annotations

from no_stall_ai.no_stall.goals.goal_evolution_v01 import (
    apply_goal_safety_filter_v01,
    build_goal_evolution_v01,
    extract_goal_signals_v01,
    propose_goal_mutations_v01,
    select_goal_mutation_v01,
)


def test_extract_goal_signals_basic() -> None:
    history_rows = [
        {"plan": {"mode": "normal"}, "correction": {"triggered": False}},
        {"plan": {"mode": "risk_taking"}, "correction": {"triggered": True}},
        {"plan": {"mode": "normal"}, "correction": {"triggered": False}},
    ]
    reinforce = {"latest_global_c_index": 0.71, "fallback_rate": 0.08}
    meta_policy = {"meta_policy": {"exploration_weight": 0.58, "stability_weight": 0.62}}
    structural = {"fitness_score": 0.81}
    knowledge = {"fitness_score": 0.67}
    evolution = {"strategy_score": 0.74}

    signals = extract_goal_signals_v01(
        history_rows=history_rows,
        reinforce_summary=reinforce,
        meta_policy=meta_policy,
        structural=structural,
        knowledge=knowledge,
        evolution=evolution,
    )

    assert 0.0 <= signals["growth_pressure"] <= 1.0
    assert 0.0 <= signals["stability_pressure"] <= 1.0
    assert 0.0 <= signals["coherence_pressure"] <= 1.0


def test_goal_mutation_selection_returns_best() -> None:
    signals = {
        "growth_pressure": 0.9,
        "stability_pressure": 0.6,
        "coherence_pressure": 0.7,
        "reconstruction_pressure": 0.2,
        "correction_frequency": 0.0,
        "risk_streak": 0.1,
    }
    proposals = propose_goal_mutations_v01(signals)
    selected = select_goal_mutation_v01(proposals)
    built = build_goal_evolution_v01(signals)

    assert selected["mode"] in {"expand_goal", "stabilize_goal", "refine_goal", "reconstruct_goal"}
    assert 0.0 <= selected["fitness"] <= 1.0
    assert built["goal_version"] == "v0.1"
    assert isinstance(built["proposals"], list)


def test_goal_safety_filter_holds_on_safe_mode() -> None:
    base = {
        "mode": "expand_goal",
        "fitness_score": 0.82,
        "goal": "expand_knowledge_exploration_frontier",
        "reason": ["growth_signal_high"],
        "goal_version": "v0.1",
    }
    guarded = apply_goal_safety_filter_v01(goal=base, safe_mode=True, correction_triggered=False)
    assert guarded["mode"] == "hold_goal"
    assert guarded["goal"] == "maintain_current_goal"
    assert guarded["safety"]["guarded"] is True
