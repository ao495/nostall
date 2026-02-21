from __future__ import annotations

import pytest

from no_stall_ai.no_stall.codegen import step_filler_mini as sfm


def test_forecast_stability_gate_in_meta(monkeypatch) -> None:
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
        lambda **kwargs: [{"pattern_id": "p1", "stability_score": 0.8, "transition_support": 0.7}],
    )
    monkeypatch.setattr(sfm, "forecast_stability", lambda history, horizon=5: 1.0)
    monkeypatch.setattr(sfm, "compute_forecast_stability", lambda history, window=10: 0.2)

    _, _, _, meta = sfm._select_patch_strategy_with_diagnostics(
        failure_type="schema_mismatch",
        router_cause="schema_mismatch",
        mode="research_opt",
    )
    raw = float(meta.get("fusion_stable_pattern_forecast_prior_raw", 0.0))
    used = float(meta.get("fusion_stable_pattern_forecast_prior_used", 0.0))
    stability = float(meta.get("fusion_forecast_stability_index", 0.0))
    assert raw == pytest.approx(1.0)
    assert stability == pytest.approx(0.2)
    assert used == pytest.approx(0.01 * (0.5 + 0.5 * 0.2))
