from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.lambda_seq_xp import load_lambda_seq_xp, update_lambda_seq_xp


def test_lambda_seq_xp_updates_success_and_fail(tmp_path: Path) -> None:
    path = tmp_path / "lambda_seq_xp.json"
    update_lambda_seq_xp(mode="research_opt", cause="sigma_drop", success=True, path=path)
    update_lambda_seq_xp(mode="research_opt", cause="sigma_drop", success=False, path=path)
    state = load_lambda_seq_xp(path=path)
    row_mode = state["by_mode"]["research_opt"]
    row_cause = state["by_cause"]["sigma_drop"]
    assert row_mode["count"] == 2.0
    assert row_cause["count"] == 2.0
    assert row_mode["success"] == 1.0
    assert row_mode["fail"] == 1.0

