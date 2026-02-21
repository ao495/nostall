from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.interaction_gamma_xp import (
    load_interaction_gamma_xp,
    update_interaction_gamma_xp,
)


def test_interaction_gamma_xp_updates_with_reward(tmp_path: Path) -> None:
    path = tmp_path / "interaction_gamma_xp.json"
    update_interaction_gamma_xp(mode="research_opt", cause="sigma_drop", reward=1.0, path=path)
    state = load_interaction_gamma_xp(path=path)
    m = state["mode"]["research_opt"]
    c = state["cause"]["sigma_drop"]
    assert float(m["xp"]) > 0.0
    assert float(c["xp"]) > 0.0

    update_interaction_gamma_xp(mode="research_opt", cause="sigma_drop", reward=-1.0, path=path)
    state2 = load_interaction_gamma_xp(path=path)
    assert float(state2["mode"]["research_opt"]["trials"]) == 2.0
    assert float(state2["cause"]["sigma_drop"]["trials"]) == 2.0
