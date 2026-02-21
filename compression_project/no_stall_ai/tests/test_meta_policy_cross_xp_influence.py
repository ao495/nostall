from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_cross_influence import (
    apply_cross_influence_to_xp,
    compute_cross_xp_influence,
    gate_cross_influence,
)


def test_meta_policy_cross_xp_influence_core() -> None:
    raw = compute_cross_xp_influence(
        meta_policy_phase="Adaptive Expansion",
        drift=0.08,
        stability=0.74,
    )
    assert 0.0 <= raw <= 1.0

    gated = raw * gate_cross_influence(0.68)
    assert 0.0 <= gated <= 0.02

    out = apply_cross_influence_to_xp(alpha=0.12, decay=0.92, boost=0.03, cross=gated)
    assert 0.0 <= out["alpha"] <= 1.0
    assert 0.0 <= out["decay"] <= 1.0
    assert -0.5 <= out["boost"] <= 0.5
