from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.beta_seq_hyper_meta import (
    load_beta_seq_hyper_meta,
    update_beta_seq_hyper_meta,
)


def test_beta_seq_hyper_updates_with_bounds(tmp_path: Path) -> None:
    path = tmp_path / "beta_seq_hyper_xp.json"
    update_beta_seq_hyper_meta(
        mode="research_opt",
        cause="sigma_drop",
        reward_alpha=1.0,
        reward_decay=-0.5,
        path=path,
    )
    update_beta_seq_hyper_meta(
        mode="research_opt",
        cause="sigma_drop",
        reward_alpha=-1.0,
        reward_decay=1.0,
        path=path,
    )
    state = load_beta_seq_hyper_meta(path=path)
    row = state["mode"]["research_opt"]
    assert row["count"] == 2.0
    assert 0.0 <= row["alpha"] <= 0.2
    assert 0.0 <= row["decay"] <= 0.2

