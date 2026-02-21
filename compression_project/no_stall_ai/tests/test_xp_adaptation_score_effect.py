from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen import step_learning_recorder as recorder


def test_recorder_applies_adaptive_xp_and_populates_fields(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(recorder, "load_distribution_xp", lambda *_args, **_kwargs: 0.2)
    monkeypatch.setattr(recorder, "save_distribution_xp", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(recorder, "compute_distribution_reward", lambda *_args, **_kwargs: 0.05)
    monkeypatch.setattr(recorder, "compute_xp_alpha", lambda *_args, **_kwargs: 0.1)
    monkeypatch.setattr(recorder, "compute_xp_decay", lambda *_args, **_kwargs: 0.9)
    monkeypatch.setattr(recorder, "compute_xp_stability", lambda *_args, **_kwargs: 1.0)
    monkeypatch.setattr(recorder, "gate_xp_alpha", lambda a, _s: a)
    monkeypatch.setattr(recorder, "gate_xp_decay", lambda d, _s: d)
    monkeypatch.setattr(recorder, "gate_xp_boost", lambda b, _s: b)
    monkeypatch.setattr(
        recorder,
        "classify_xp_regime",
        lambda **_kwargs: {
            "regime": "B",
            "alpha_factor": 1.0,
            "decay_factor": 1.0,
            "boost_factor": 1.0,
        },
    )
    monkeypatch.setattr(recorder, "compute_xp_based_distribution_boost", lambda xp: xp * 0.1)
    monkeypatch.setattr(recorder, "update_xp_state", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(recorder, "update_lambda_seq_xp", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(recorder, "update_beta_seq_xp", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(recorder, "resolve_interaction_gamma_reward_hyper", lambda **_kwargs: {})
    monkeypatch.setattr(
        recorder,
        "resolve_interaction_gamma_reward_gains",
        lambda **_kwargs: (0.0, 0.0, 0.0, 0.0),
    )
    monkeypatch.setattr(recorder, "update_interaction_gamma_reward_hyper", lambda **_kwargs: None)
    monkeypatch.setattr(recorder, "update_interaction_gamma_reward_meta", lambda **_kwargs: None)
    monkeypatch.setattr(recorder, "resolve_hyper_params", lambda **_kwargs: (0.0, 0.0, 0.0, 0.0))
    monkeypatch.setattr(recorder, "update_beta_seq_hyper_meta", lambda **_kwargs: None)
    monkeypatch.setattr(recorder, "update_beta_seq_meta", lambda **_kwargs: None)
    monkeypatch.setattr(
        recorder,
        "resolve_interaction_gamma_hyper_params",
        lambda **_kwargs: (0.0, 0.0, 0.0, 0.0),
    )
    monkeypatch.setattr(recorder, "update_interaction_gamma_hyper_meta", lambda **_kwargs: None)
    monkeypatch.setattr(recorder, "update_interaction_gamma_xp", lambda **_kwargs: None)
    monkeypatch.setattr(recorder, "record_step_sequence_event", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(recorder, "record_step_interaction_event", lambda *_args, **_kwargs: None)

    event = recorder.record_step_learning_event(
        node="n1",
        mini_id="mini_a",
        strategy_mode="research_opt",
        structure_route=["s", "n1", "g"],
        input_schema_ok=True,
        output_schema_ok=True,
        constraint_violations=[],
        success=True,
        raw_output={"ok": True},
        safe_fallback_used=False,
        out_dir=tmp_path,
        metrics={"drift_after": 0.1},
        fusion_score_after_policy_distribution=0.50,
        fusion_score_after_distribution_xp=0.55,
        fusion_global_stability=0.8,
        fusion_forecast_stability_index=0.9,
    )

    # new_xp = 0.2 * 0.9 + 0.1 * 0.05 = 0.185
    assert abs(float(event["fusion_distribution_xp_adapted"]) - 0.185) < 1e-9
    assert float(event["fusion_distribution_xp_alpha"]) == 0.1
    assert float(event["fusion_distribution_xp_decay"]) == 0.9
    assert abs(float(event["fusion_distribution_xp_boost"]) - 0.0185) < 1e-9
    assert float(event["fusion_score_after_distribution_xp_adapted"]) == 0.55
