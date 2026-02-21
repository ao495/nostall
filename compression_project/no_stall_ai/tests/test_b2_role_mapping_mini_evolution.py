from __future__ import annotations

from no_stall_ai.no_stall import mini_evolution as evo


def test_b2_evaluator_bonus_applied(monkeypatch) -> None:
    manager = evo.MiniEvolutionManager()
    monkeypatch.setattr(evo, "_load_kernel_reward_mix", lambda: {})
    monkeypatch.setattr(evo, "_load_kernel_law_bias", lambda: {})
    monkeypatch.setattr(
        evo,
        "_load_zero_api_metrics",
        lambda: {"match_rate": 0.8, "structural_cosine": 0.6},
    )
    monkeypatch.setattr(
        evo,
        "_load_kernel_metrics",
        lambda: {"stability_score": 0.0, "drift": 1.0},
    )

    profiles = {
        "m1": {
            "fitness": {"success_rate": 0.5, "usage_count": 10, "future_growth_score": 0.2},
            "role": "evaluator",
        }
    }
    out = manager.evaluate_minis(profiles, {"m1": 0.1}, {"m1": 0.2})
    assert out["m1"]["b2_evaluator_bonus"] > 0.0
    assert out["m1"]["b2_stabilizer_bonus"] == 0.0


def test_b2_stabilizer_bonus_applied(monkeypatch) -> None:
    manager = evo.MiniEvolutionManager()
    monkeypatch.setattr(evo, "_load_kernel_reward_mix", lambda: {})
    monkeypatch.setattr(evo, "_load_kernel_law_bias", lambda: {})
    monkeypatch.setattr(evo, "_load_zero_api_metrics", lambda: {"match_rate": 0.0, "structural_cosine": 0.0})
    monkeypatch.setattr(
        evo,
        "_load_kernel_metrics",
        lambda: {"stability_score": 0.9, "drift": 0.1},
    )

    profiles = {
        "m1": {
            "fitness": {"success_rate": 0.5, "usage_count": 10, "future_growth_score": 0.2},
            "role": "stabilizer",
        }
    }
    out = manager.evaluate_minis(profiles, {"m1": 0.1}, {"m1": 0.2})
    assert out["m1"]["b2_stabilizer_bonus"] > 0.0
    assert out["m1"]["b2_evaluator_bonus"] == 0.0

