from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.interaction_gamma_reward_meta import (
    resolve_interaction_gamma_reward_gains,
    update_interaction_gamma_reward_meta,
)


def test_interaction_gamma_reward_selection_changes_by_feedback(tmp_path: Path) -> None:
    path = tmp_path / "interaction_gamma_reward_meta.json"
    for _ in range(8):
        update_interaction_gamma_reward_meta(
            mode="creative_opt",
            cause="mini_bias",
            reward_success=1.0,
            reward_failure=-0.4,
            reward_drift=0.8,
            reward_violation=-0.2,
            path=path,
        )
    for _ in range(8):
        update_interaction_gamma_reward_meta(
            mode="robust_opt",
            cause="law_reject",
            reward_success=-0.5,
            reward_failure=1.0,
            reward_drift=-0.3,
            reward_violation=0.9,
            path=path,
        )
    s1, f1, d1, v1 = resolve_interaction_gamma_reward_gains(
        mode="creative_opt",
        cause="mini_bias",
        path=path,
    )
    s2, f2, d2, v2 = resolve_interaction_gamma_reward_gains(
        mode="robust_opt",
        cause="law_reject",
        path=path,
    )
    assert s1 != s2 or d1 != d2
    assert f1 != f2 or v1 != v2
