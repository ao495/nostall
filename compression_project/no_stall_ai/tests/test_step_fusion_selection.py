from __future__ import annotations

from no_stall_ai.no_stall.codegen import step_filler_mini as sfm


def test_fusion_prior_affects_selection(monkeypatch) -> None:
    monkeypatch.setattr(
        sfm,
        "load_xp_state",
        lambda *args, **kwargs: {
            "schema_clamp": {"success": 1.0, "fail": 1.0},
            "minimal_safety": {"success": 1.0, "fail": 1.0},
        },
    )
    monkeypatch.setattr(
        sfm,
        "dynamic_lambda_seq",
        lambda **kwargs: (0.0, {"beta_mode_final": 0.0, "beta_cause_final": 0.0}),
    )
    monkeypatch.setattr(sfm, "sequence_prior_for_strategy", lambda *args, **kwargs: 0.0)
    monkeypatch.setattr(
        sfm,
        "resolve_interaction_gamma",
        lambda **kwargs: (0.0, 0.0, 0.0),
    )
    monkeypatch.setattr(
        sfm,
        "resolve_interaction_gamma_hyper_params",
        lambda **kwargs: (0.05, 0.02, 0.05, 0.02),
    )
    monkeypatch.setattr(
        sfm,
        "resolve_interaction_gamma_reward_gains",
        lambda **kwargs: (0.5, -0.4, 0.2, -0.3),
    )
    monkeypatch.setattr(
        sfm,
        "resolve_interaction_gamma_reward_hyper",
        lambda **kwargs: {
            "alpha_success": 0.06,
            "decay_success": 0.02,
            "alpha_failure": 0.06,
            "decay_failure": 0.02,
            "alpha_drift": 0.06,
            "decay_drift": 0.02,
            "alpha_violation": 0.06,
            "decay_violation": 0.02,
        },
    )
    monkeypatch.setattr(sfm, "load_fusion_history_window", lambda **kwargs: [])
    monkeypatch.setattr(sfm, "compute_fusion_score", lambda *args, **kwargs: 1.0)
    monkeypatch.setattr(
        sfm,
        "interaction_prior_for_strategy",
        lambda strategy, **kwargs: 0.8 if strategy == "schema_clamp" else -0.2,
    )
    strategy = sfm.select_patch_strategy(
        failure_type="schema_mismatch",
        router_cause="schema_mismatch",
        mode="research_opt",
    )
    assert strategy == "schema_clamp"
