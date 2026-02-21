from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen import step_filler_mini
from no_stall_ai.no_stall.codegen.beta_seq_meta import save_beta_seq_meta
from no_stall_ai.no_stall.codegen.step_patch_xp import save_xp_state
from no_stall_ai.no_stall.codegen.lambda_seq_xp import save_lambda_seq_xp


def test_strategy_mapping_basic(tmp_path: Path, monkeypatch) -> None:
    xp_path = tmp_path / "xp.json"
    seq_path = tmp_path / "seq.json"
    lambda_xp_path = tmp_path / "lambda.json"
    beta_meta_path = tmp_path / "beta_meta.json"
    save_xp_state({}, path=xp_path)
    seq_path.write_text('{"recent": [], "pattern_strategy_stats": {}}', encoding="utf-8")
    save_lambda_seq_xp({}, path=lambda_xp_path)
    save_beta_seq_meta({}, path=beta_meta_path)
    monkeypatch.setattr(step_filler_mini, "_XP_PATH", xp_path)
    monkeypatch.setattr(step_filler_mini, "_SEQUENCE_STATE_PATH", seq_path)
    monkeypatch.setattr(step_filler_mini, "_LAMBDA_XP_PATH", lambda_xp_path)
    monkeypatch.setattr(step_filler_mini, "_BETA_META_PATH", beta_meta_path)

    assert step_filler_mini.select_patch_strategy("schema_mismatch", "schema_mismatch", "default") == "schema_clamp"
    assert step_filler_mini.select_patch_strategy("over_generation", "unknown", "x") == "length_limit"
    assert step_filler_mini.select_patch_strategy("anything", "mode_mismatch", "robust_opt") == "mode_alignment"
    assert step_filler_mini.select_patch_strategy("", "", "") == "minimal_safety"
