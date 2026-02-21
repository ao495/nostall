from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_influence_engine import route_influence_to_score


def test_meta_policy_influence_score_effect() -> None:
    base_score = 1.25
    influence = route_influence_to_score(0.012)
    after = base_score * (1.0 + influence)

    assert influence > 0.0
    assert after > base_score
    assert after == base_score * (1.0 + influence)
