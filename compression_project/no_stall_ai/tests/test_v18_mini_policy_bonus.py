from __future__ import annotations

from no_stall_ai.no_stall import mini_evolution as evo


def test_v18_scheduler_policy_bonus_applied(monkeypatch) -> None:
    manager = evo.MiniEvolutionManager()
    monkeypatch.setattr(evo, "_load_kernel_reward_mix", lambda: {})
    monkeypatch.setattr(evo, "_load_kernel_law_bias", lambda: {})
    monkeypatch.setattr(evo, "_load_zero_api_metrics", lambda: {"match_rate": 0.8, "structural_cosine": 0.0})
    monkeypatch.setattr(evo, "_load_kernel_metrics", lambda: {"stability_score": 0.5, "drift": 0.1})
    monkeypatch.setattr(
        evo,
        "_load_scheduler_mini_policy",
        lambda: {
            "scheduler_weights": {
                "drift_variance": 0.42,
                "match_rate": 0.18,
                "role_ratio_diff": 0.12,
                "revision_recent": 0.16,
                "failure_count_recent": 0.12,
            },
            "alpha": 0.05,
            "context": {"role_ratio_diff": 0.08, "revision_recent": 0, "failure_count_recent": 0},
        },
    )

    profiles = {
        "m1": {"fitness": {"success_rate": 0.5, "usage_count": 10, "future_growth_score": 0.2}, "role": "evaluator"}
    }
    out = manager.evaluate_minis(profiles, {"m1": 0.1}, {"m1": 0.2})
    assert "scheduler_policy_bonus" in out["m1"]
    assert "scheduler_policy_trace" in out["m1"]
    assert isinstance(out["m1"]["scheduler_policy_bonus"], float)

