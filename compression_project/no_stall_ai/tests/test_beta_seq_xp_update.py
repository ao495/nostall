from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.beta_seq_xp import load_beta_seq_xp, update_beta_seq_xp


def test_beta_seq_xp_updates(tmp_path: Path) -> None:
    path = tmp_path / "beta_seq_xp.json"
    update_beta_seq_xp(mode="research_opt", cause="sigma_drop", success=True, path=path)
    update_beta_seq_xp(mode="research_opt", cause="sigma_drop", success=False, path=path)
    state = load_beta_seq_xp(path=path)
    assert state["beta_mode"]["research_opt"]["count"] == 2.0
    assert state["beta_cause"]["sigma_drop"]["count"] == 2.0
    assert state["beta_mode"]["research_opt"]["success"] == 1.0
    assert state["beta_mode"]["research_opt"]["fail"] == 1.0

