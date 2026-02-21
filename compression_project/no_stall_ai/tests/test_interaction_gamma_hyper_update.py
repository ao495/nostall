from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.interaction_gamma_hyper_meta import (
    load_interaction_gamma_hyper_meta,
    update_interaction_gamma_hyper_meta,
)


def test_interaction_gamma_hyper_updates_alpha_decay(tmp_path: Path) -> None:
    path = tmp_path / "interaction_gamma_hyper_xp.json"
    update_interaction_gamma_hyper_meta(
        mode="research_opt",
        cause="sigma_drop",
        reward_alpha=1.0,
        reward_decay=-0.5,
        path=path,
    )
    state = load_interaction_gamma_hyper_meta(path=path)
    m = state["mode"]["research_opt"]
    c = state["cause"]["sigma_drop"]
    assert float(m["alpha"]) >= 0.01
    assert float(c["alpha"]) >= 0.01
    assert float(m["decay"]) >= 0.0
    assert float(c["decay"]) >= 0.0
