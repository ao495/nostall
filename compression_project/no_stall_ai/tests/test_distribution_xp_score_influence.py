from __future__ import annotations

import math

from no_stall_ai.no_stall.codegen import step_filler_mini as sfm


def test_distribution_xp_score_multiplier(monkeypatch) -> None:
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
    monkeypatch.setattr(sfm, "sequence_prior_for_strategy", lambda *args, **kwargs: 0.0)
    monkeypatch.setattr(sfm, "interaction_prior_for_strategy", lambda *args, **kwargs: 0.0)
    monkeypatch.setattr(sfm, "compute_fusion_score", lambda **kwargs: 0.0)
    monkeypatch.setattr(
        sfm,
        "load_recent_fusion_signals",
        lambda **kwargs: {"timeline": [], "clusters": [], "transitions": [], "success_series": []},
    )
    monkeypatch.setattr(sfm, "compute_transition_prior", lambda *args, **kwargs: {"transition_prior": 0.0})
    monkeypatch.setattr(sfm, "compute_stability_index", lambda *args, **kwargs: 0.8)
    monkeypatch.setattr(sfm, "apply_stability_gate", lambda p, idx: p)
    monkeypatch.setattr(sfm, "compute_stable_patterns", lambda **kwargs: {"stable_patterns": []})
    monkeypatch.setattr(sfm, "compute_pattern_prior", lambda *args, **kwargs: 0.0)
    monkeypatch.setattr(sfm, "load_recent_pattern_history", lambda **kwargs: [])
    monkeypatch.setattr(sfm, "compute_pattern_temporal_weight", lambda *args, **kwargs: 0.0)
    monkeypatch.setattr(sfm, "compute_pattern_drift", lambda *args, **kwargs: {})
    monkeypatch.setattr(sfm, "forecast_stability", lambda *args, **kwargs: 0.0)
    monkeypatch.setattr(sfm, "compute_forecast_stability", lambda *args, **kwargs: 1.0)
    monkeypatch.setattr(sfm, "apply_forecast_stability_gate", lambda p, s: p)
    monkeypatch.setattr(sfm, "compute_global_stability", lambda *args, **kwargs: 0.90)
    monkeypatch.setattr(sfm, "classify_global_stability", lambda *args, **kwargs: "Stable")
    monkeypatch.setattr(sfm, "load_recent_propagation_history", lambda **kwargs: [{"fusion_propagation_bias": 0.02}] * 20)
    monkeypatch.setattr(sfm, "compute_temporal_distribution", lambda *args, **kwargs: {"temporal_weight": 1.0})
    monkeypatch.setattr(sfm, "combine_distribution", lambda base, temporal_factor: {**base, "temporal_weight": 1.0})
    monkeypatch.setattr(sfm, "load_distribution_xp", lambda *args, **kwargs: 0.1)
    monkeypatch.setattr(sfm, "compute_xp_based_distribution_boost", lambda xp: 0.02)
    monkeypatch.setattr(sfm, "compute_xp_stability", lambda *_args, **_kwargs: 1.0)
    monkeypatch.setattr(sfm, "gate_xp_alpha", lambda a, _s: a)
    monkeypatch.setattr(sfm, "gate_xp_decay", lambda d, _s: d)
    monkeypatch.setattr(sfm, "gate_xp_boost", lambda b, _s: b)
    monkeypatch.setattr(
        sfm,
        "classify_xp_regime",
        lambda **_kwargs: {
            "regime": "B",
            "alpha_factor": 1.0,
            "decay_factor": 1.0,
            "boost_factor": 1.0,
        },
    )

    _, _, _, meta = sfm._select_patch_strategy_with_diagnostics(
        failure_type="schema_mismatch",
        router_cause="schema_mismatch",
        mode="research_opt",
    )
    confidence = 1.0 - math.exp(-(2.0 / 20.0))
    # propagation 1.04, mini final 1.02 (p=0.04 band), xp boost 1.02
    expected = 0.5 * confidence * 1.04 * 1.02 * 1.02
    assert abs(float(meta["fusion_score_after_distribution_xp"]) - expected) < 1e-9
    assert float(meta["fusion_distribution_xp_boost"]) == 0.02
