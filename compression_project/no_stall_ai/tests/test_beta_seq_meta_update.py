from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.beta_seq_meta import load_beta_seq_meta, update_beta_seq_meta


def test_beta_seq_meta_updates_and_bounds(tmp_path: Path) -> None:
    path = tmp_path / "beta_seq_meta.json"
    update_beta_seq_meta(
        mode="research_opt",
        cause="sigma_drop",
        success=True,
        drift_after=0.01,
        lambda_seq_used=0.22,
        path=path,
    )
    update_beta_seq_meta(
        mode="research_opt",
        cause="sigma_drop",
        success=False,
        drift_after=0.30,
        lambda_seq_used=0.10,
        path=path,
    )
    state = load_beta_seq_meta(path=path)
    row = state["mode"]["research_opt"]
    assert row["count"] == 2.0
    assert 0.0 <= row["base_beta"] <= 0.2
    assert 0.05 <= row["beta_gain"] <= 0.3

