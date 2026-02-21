from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.interaction_gamma_reward_hyper import (
    load_interaction_gamma_reward_hyper,
    update_interaction_gamma_reward_hyper,
)


def test_interaction_gamma_reward_hyper_update(tmp_path: Path) -> None:
    path = tmp_path / "interaction_gamma_reward_hyper.json"
    update_interaction_gamma_reward_hyper(
        mode="research_opt",
        cause="sigma_drop",
        reward_terms={"success": 1.0, "failure": -0.4, "drift": 0.8, "violation": -0.2},
        path=path,
    )
    state = load_interaction_gamma_reward_hyper(path=path)
    row = state["mode"]["research_opt"]
    assert 0.01 <= float(row["alpha_success"]) <= 0.25
    assert 0.00 <= float(row["decay_success"]) <= 0.15
    assert float(row["count"]) == 1.0
