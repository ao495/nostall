from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.interaction_gamma_reward_meta import (
    load_interaction_gamma_reward_meta,
    update_interaction_gamma_reward_meta,
)


def test_interaction_gamma_reward_meta_update(tmp_path: Path) -> None:
    path = tmp_path / "interaction_gamma_reward_meta.json"
    update_interaction_gamma_reward_meta(
        mode="research_opt",
        cause="sigma_drop",
        reward_success=1.0,
        reward_failure=-0.3,
        reward_drift=0.7,
        reward_violation=-0.2,
        path=path,
    )
    state = load_interaction_gamma_reward_meta(path=path)
    m = state["mode"]["research_opt"]
    c = state["cause"]["sigma_drop"]
    assert 0.0 <= float(m["reward_gain_success"]) <= 1.0
    assert -1.0 <= float(c["reward_gain_failure"]) <= 0.0
    assert float(m["count"]) == 1.0
