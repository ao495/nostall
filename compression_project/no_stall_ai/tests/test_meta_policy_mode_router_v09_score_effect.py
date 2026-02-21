from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_mode_router import compute_mode_bias


def test_meta_policy_mode_router_v09_score_effect() -> None:
    base_score = 1.05
    bias = compute_mode_bias(
        "Stable",
        "Converging",
        0.82,
        coherence_state="coherent",
        self_audit_state="Balanced_policy",
    )
    score_after = base_score * (1.0 + bias)

    assert 0.0 <= bias <= 0.05
    assert score_after >= base_score

