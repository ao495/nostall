from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_cross_influence import (
    apply_cross_influence_to_xp,
    gate_cross_influence,
)


def test_meta_policy_cross_xp_score_effect() -> None:
    base_score = 1.3
    gated = gate_cross_influence(0.7) * 0.6
    xp = apply_cross_influence_to_xp(alpha=0.1, decay=0.9, boost=0.02, cross=gated)
    after = base_score * (1.0 + gated)

    assert xp["alpha"] > 0.0
    assert xp["decay"] > 0.0
    assert after > base_score
