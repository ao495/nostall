from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.interaction_gamma_reward_hyper import (
    resolve_interaction_gamma_reward_hyper,
    update_interaction_gamma_reward_hyper,
)


def test_interaction_gamma_reward_hyper_selection_changes(tmp_path: Path) -> None:
    path = tmp_path / "interaction_gamma_reward_hyper.json"
    for _ in range(8):
        update_interaction_gamma_reward_hyper(
            mode="creative_opt",
            cause="mini_bias",
            reward_terms={"success": 1.0, "failure": -0.3, "drift": 0.8, "violation": -0.2},
            path=path,
        )
    for _ in range(8):
        update_interaction_gamma_reward_hyper(
            mode="robust_opt",
            cause="law_reject",
            reward_terms={"success": -0.8, "failure": 1.0, "drift": -0.5, "violation": 0.9},
            path=path,
        )
    a = resolve_interaction_gamma_reward_hyper(mode="creative_opt", cause="mini_bias", path=path)
    b = resolve_interaction_gamma_reward_hyper(mode="robust_opt", cause="law_reject", path=path)
    assert a["alpha_success"] != b["alpha_success"] or a["decay_success"] != b["decay_success"]
