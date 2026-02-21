from __future__ import annotations

from no_stall_ai.no_stall import mini_evolution as evo


def test_kernel_fitness_term_positive_when_success_mix_high() -> None:
    term = evo._compute_kernel_fitness_term(
        {
            "success": 0.8,
            "goal_progress": 0.3,
            "runtime_eff": 0.4,
            "drift_penalty": -0.2,
        }
    )
    assert term > 0.0


def test_evaluate_minis_applies_kernel_term(monkeypatch) -> None:
    manager = evo.MiniEvolutionManager()
    monkeypatch.setattr(
        evo,
        "_load_kernel_reward_mix",
        lambda: {"success": 1.0, "goal_progress": 0.0, "runtime_eff": 0.0, "drift_penalty": 0.0},
    )

    profiles = {"m1": {"fitness": {"success_rate": 0.5, "usage_count": 20, "future_growth_score": 0.2}}}
    drift = {"m1": 0.0}
    future = {"m1": 0.2}
    out = manager.evaluate_minis(profiles, drift, future)

    base = evo.compute_evo_score(0.5, 0.0, 0.2)
    assert out["m1"]["evo_score"] > base
    assert out["m1"]["kernel_term"] > 0.0


def test_kernel_selector_term_zero_when_law_bias_zero() -> None:
    term = evo._compute_kernel_selector_term(
        {
            "consistency_law": 0.0,
            "drift_correction_law": 0.0,
            "cost_efficiency_law": 0.0,
            "mode_selection_law": 0.0,
        },
        {"stability_variance": 0.2, "drift": 0.1, "runtime_norm": 0.3, "primary_mode": "stabilize"},
    )
    assert term == 0.0


def test_evaluate_minis_applies_selector_term(monkeypatch) -> None:
    manager = evo.MiniEvolutionManager()
    monkeypatch.setattr(
        evo,
        "_load_kernel_reward_mix",
        lambda: {"success": 0.0, "goal_progress": 0.0, "runtime_eff": 0.0, "drift_penalty": 0.0},
    )
    monkeypatch.setattr(
        evo,
        "_load_kernel_law_bias",
        lambda: {
            "consistency_law": 1.0,
            "drift_correction_law": 1.0,
            "cost_efficiency_law": 0.0,
            "mode_selection_law": 1.0,
        },
    )

    profiles = {
        "m1": {
            "fitness": {"success_rate": 0.5, "usage_count": 20, "future_growth_score": 0.2, "avg_latency_ms": 120.0},
            "strategy_mode": "stabilize",
        }
    }
    drift = {"m1": 0.1}
    future = {"m1": 0.2}
    out = manager.evaluate_minis(profiles, drift, future)

    assert out["m1"]["kernel_selector_term"] != 0.0
    assert out["m1"]["selector_score"] == (
        out["m1"]["evo_score"]
        + out["m1"]["kernel_selector_term"]
        + out["m1"]["diversity_bonus"]
        + out["m1"]["b2_evaluator_bonus"]
        + out["m1"]["b2_stabilizer_bonus"]
        + out["m1"]["scheduler_policy_bonus"]
    )
