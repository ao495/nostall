from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_mode_router import (
    compute_mode_bias,
    compute_mode_bias_from_coherence,
    compute_mode_bias_from_self_audit,
)


def test_meta_policy_mode_router_v09_core() -> None:
    base = compute_mode_bias("Adaptive", "Adaptive Expansion", 0.65)
    coherent = compute_mode_bias(
        "Adaptive",
        "Adaptive Expansion",
        0.65,
        coherence_state="coherent",
        self_audit_state="Balanced_policy",
    )
    divergent = compute_mode_bias(
        "Adaptive",
        "Adaptive Expansion",
        0.65,
        coherence_state="divergent",
        self_audit_state="Underfit_policy",
    )

    assert 0.0 <= base <= 0.05
    assert 0.0 <= coherent <= 0.05
    assert 0.0 <= divergent <= 0.05
    assert coherent != divergent

    assert compute_mode_bias_from_coherence("coherent") > compute_mode_bias_from_coherence("divergent")
    assert compute_mode_bias_from_self_audit("Underfit_policy") != 0.0

