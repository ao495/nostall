from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen import step_filler_mini
from no_stall_ai.no_stall.codegen.beta_seq_meta import save_beta_seq_meta
from no_stall_ai.no_stall.codegen.step_patch_xp import save_xp_state, update_xp_state, load_xp_state
from no_stall_ai.no_stall.codegen.lambda_seq_xp import save_lambda_seq_xp


def test_low_sample_overfit_is_suppressed(tmp_path: Path, monkeypatch) -> None:
    xp_path = tmp_path / "xp.json"
    seq_path = tmp_path / "seq.json"
    lambda_xp_path = tmp_path / "lambda.json"
    beta_meta_path = tmp_path / "beta_meta.json"
    save_xp_state(
        {
            "schema_clamp": {"success": 1.0, "fail": 0.0, "alpha": 0.15, "decay": 0.98},
            "length_limit": {"success": 8.0, "fail": 2.0, "alpha": 0.15, "decay": 0.98},
            "minimal_safety": {"success": 0.0, "fail": 0.0, "alpha": 0.15, "decay": 0.98},
        },
        path=xp_path,
    )
    seq_path.write_text('{"recent": [], "pattern_strategy_stats": {}}', encoding="utf-8")
    save_lambda_seq_xp({}, path=lambda_xp_path)
    save_beta_seq_meta({}, path=beta_meta_path)
    monkeypatch.setattr(step_filler_mini, "_XP_PATH", xp_path)
    monkeypatch.setattr(step_filler_mini, "_SEQUENCE_STATE_PATH", seq_path)
    monkeypatch.setattr(step_filler_mini, "_LAMBDA_XP_PATH", lambda_xp_path)
    monkeypatch.setattr(step_filler_mini, "_BETA_META_PATH", beta_meta_path)
    selected = step_filler_mini.select_patch_strategy(
        failure_type="over_generation",
        router_cause="schema_mismatch",
        mode="structure_opt",
    )
    # Without confidence weighting, schema_clamp(1/1) would dominate.
    assert selected == "length_limit"


def test_decay_reduces_past_counts(tmp_path: Path) -> None:
    xp_path = tmp_path / "xp.json"
    save_xp_state(
        {
            "schema_clamp": {"success": 10.0, "fail": 4.0, "alpha": 0.20, "decay": 0.90},
        },
        path=xp_path,
    )
    update_xp_state(strategy="schema_clamp", success=True, path=xp_path)
    state = load_xp_state(path=xp_path)
    row = state["schema_clamp"]
    # decay applied first, then alpha increment
    assert row["success"] < 10.0 + 0.20
    assert row["fail"] < 4.0
    assert row["success"] > 0.0


def test_selection_stabilizes_after_repeated_feedback(tmp_path: Path, monkeypatch) -> None:
    xp_path = tmp_path / "xp.json"
    seq_path = tmp_path / "seq.json"
    lambda_xp_path = tmp_path / "lambda.json"
    beta_meta_path = tmp_path / "beta_meta.json"
    save_xp_state(
        {
            "constraint_repair": {"success": 0.0, "fail": 0.0, "alpha": 0.20, "decay": 0.98},
            "minimal_safety": {"success": 0.0, "fail": 0.0, "alpha": 0.20, "decay": 0.98},
        },
        path=xp_path,
    )
    # Grow clear preference for constraint_repair
    for _ in range(8):
        update_xp_state(strategy="constraint_repair", success=True, path=xp_path)
    for _ in range(5):
        update_xp_state(strategy="minimal_safety", success=False, path=xp_path)
    seq_path.write_text('{"recent": [], "pattern_strategy_stats": {}}', encoding="utf-8")
    save_lambda_seq_xp({}, path=lambda_xp_path)
    save_beta_seq_meta({}, path=beta_meta_path)
    monkeypatch.setattr(step_filler_mini, "_XP_PATH", xp_path)
    monkeypatch.setattr(step_filler_mini, "_SEQUENCE_STATE_PATH", seq_path)
    monkeypatch.setattr(step_filler_mini, "_LAMBDA_XP_PATH", lambda_xp_path)
    monkeypatch.setattr(step_filler_mini, "_BETA_META_PATH", beta_meta_path)

    chosen = [
        step_filler_mini.select_patch_strategy(
            failure_type="constraint_violation",
            router_cause="constraint_violation",
            mode="robust_opt",
        )
        for _ in range(6)
    ]
    assert all(x == "constraint_repair" for x in chosen)
