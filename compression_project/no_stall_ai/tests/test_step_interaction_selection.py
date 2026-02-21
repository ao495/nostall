from __future__ import annotations

from no_stall_ai.no_stall.codegen import step_filler_mini as sfm


def test_interaction_prior_affects_strategy_selection(monkeypatch) -> None:
    def fake_xp_state(*args, **kwargs):
        return {
            "schema_clamp": {"success": 1.0, "fail": 1.0},
            "minimal_safety": {"success": 1.0, "fail": 1.0},
        }

    monkeypatch.setattr(sfm, "load_xp_state", fake_xp_state)
    monkeypatch.setattr(
        sfm,
        "dynamic_lambda_seq",
        lambda **kwargs: (0.0, {"beta_mode_final": 0.0, "beta_cause_final": 0.0}),
    )
    monkeypatch.setattr(sfm, "sequence_prior_for_strategy", lambda *args, **kwargs: 0.0)

    def fake_interaction_prior(strategy, **kwargs):
        return 0.9 if strategy == "schema_clamp" else -0.2

    monkeypatch.setattr(sfm, "interaction_prior_for_strategy", fake_interaction_prior)
    strategy = sfm.select_patch_strategy(
        failure_type="schema_mismatch",
        router_cause="schema_mismatch",
        mode="research_opt",
    )
    assert strategy == "schema_clamp"
