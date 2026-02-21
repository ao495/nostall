from __future__ import annotations

from no_stall_ai.no_stall.codegen import step_filler_mini as sfm


def test_temporal_final_prior_is_bounded(monkeypatch) -> None:
    monkeypatch.setattr(
        sfm,
        "load_xp_state",
        lambda path, strategies: {s: {"success": 1.0, "fail": 1.0} for s in strategies},
    )
    monkeypatch.setattr(sfm, "dynamic_lambda_seq", lambda **kwargs: (0.0, {}))
    monkeypatch.setattr(sfm, "resolve_interaction_gamma_hyper_params", lambda **kwargs: (0.0, 0.0, 0.0, 0.0))
    monkeypatch.setattr(sfm, "resolve_interaction_gamma", lambda **kwargs: (0.0, 0.0, 0.0))
    monkeypatch.setattr(sfm, "resolve_interaction_gamma_reward_gains", lambda **kwargs: (0.0, 0.0, 0.0, 0.0))
    monkeypatch.setattr(sfm, "resolve_interaction_gamma_reward_hyper", lambda **kwargs: {})
    monkeypatch.setattr(sfm, "compute_fusion_score", lambda **kwargs: 0.0)
    monkeypatch.setattr(
        sfm,
        "load_recent_fusion_signals",
        lambda **kwargs: {"timeline": [], "clusters": [], "transitions": [], "success_series": []},
    )
    monkeypatch.setattr(sfm, "compute_stability_index", lambda *args, **kwargs: 0.8)
    monkeypatch.setattr(sfm, "apply_stability_gate", lambda p, idx: p)
    monkeypatch.setattr(
        sfm,
        "compute_stable_patterns",
        lambda **kwargs: {"stable_patterns": [{"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7}]},
    )
    monkeypatch.setattr(
        sfm,
        "load_recent_pattern_history",
        lambda **kwargs: [
            {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
            {"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7},
        ],
    )

    _, _, _, meta = sfm._select_patch_strategy_with_diagnostics(
        failure_type="schema_mismatch",
        router_cause="schema_mismatch",
        mode="research_opt",
    )
    prior = float(meta.get("fusion_stable_pattern_prior_used", 0.0))
    final_prior = float(meta.get("fusion_stable_pattern_final_prior", 0.0))
    assert prior > 0.0
    assert final_prior >= prior * 0.5
    assert final_prior <= prior
