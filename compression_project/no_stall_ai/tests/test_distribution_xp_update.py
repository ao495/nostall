from __future__ import annotations

from no_stall_ai.no_stall.codegen.distribution_xp_learning import (
    compute_distribution_reward,
    compute_xp_based_distribution_boost,
    update_distribution_xp,
)


def test_distribution_xp_chain() -> None:
    r = compute_distribution_reward(step_success=True, score_delta=0.01)
    assert -0.02 <= r <= 0.05
    xp = update_distribution_xp(0.0, r)
    assert -1.0 <= xp <= 1.0
    boost = compute_xp_based_distribution_boost(xp)
    assert -0.03 <= boost <= 0.05

