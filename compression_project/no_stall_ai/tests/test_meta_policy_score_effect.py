from __future__ import annotations

from no_stall_ai.no_stall.codegen import step_filler_mini as sfm


def test_meta_policy_extraction_does_not_change_score(monkeypatch) -> None:
    # v0.1 requirement: fingerprint extraction only, no score influence.
    monkeypatch.setattr(
        sfm,
        "compute_meta_policy_fingerprint",
        lambda payload: {"regime": "A", "policy_vector": [1.0] * 21},
    )
    _, _, _, meta_a = sfm._select_patch_strategy_with_diagnostics(
        failure_type="constraint_violation",
        router_cause="sigma_drop",
        mode="robust_opt",
    )

    monkeypatch.setattr(
        sfm,
        "compute_meta_policy_fingerprint",
        lambda payload: {"regime": "C", "policy_vector": [-1.0] * 21},
    )
    _, _, _, meta_b = sfm._select_patch_strategy_with_diagnostics(
        failure_type="constraint_violation",
        router_cause="sigma_drop",
        mode="robust_opt",
    )

    assert meta_a.get("fusion_score_after_xp_regime") == meta_b.get("fusion_score_after_xp_regime")

