from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen import step_filler_mini
from no_stall_ai.no_stall.codegen.beta_seq_meta import save_beta_seq_meta
from no_stall_ai.no_stall.codegen.step_patch_xp import save_xp_state


def test_lambda_seq_is_injected_into_recorder(monkeypatch, tmp_path: Path) -> None:
    xp = tmp_path / "xp.json"
    seq_state = tmp_path / "seq_state.json"
    lambda_xp = tmp_path / "lambda_xp.json"
    beta_meta = tmp_path / "beta_meta.json"
    save_xp_state({"schema_clamp": {"success": 10, "fail": 2}}, path=xp)
    seq_state.write_text('{"recent": [], "pattern_strategy_stats": {}}', encoding="utf-8")
    save_beta_seq_meta({}, path=beta_meta)

    monkeypatch.setattr(step_filler_mini, "_XP_PATH", xp)
    monkeypatch.setattr(step_filler_mini, "_SEQUENCE_STATE_PATH", seq_state)
    monkeypatch.setattr(step_filler_mini, "_LAMBDA_XP_PATH", lambda_xp)
    monkeypatch.setattr(step_filler_mini, "_BETA_META_PATH", beta_meta)

    captured = {}

    def fake_record_step_learning_event(**kwargs):
        captured.update(kwargs)
        return {}

    monkeypatch.setattr(step_filler_mini, "record_step_learning_event", fake_record_step_learning_event)

    def runner(payload: dict) -> dict:
        return {"value": 1}

    out = step_filler_mini.fill_step_logic(
        node_id="n1",
        intent="test",
        data={},
        context={"__mini_step_runner__": runner},
        input_schema={},
        output_schema={"value": "int"},
        constraints=[],
        prev_nodes=[],
        next_nodes=[],
        strategy_mode="research_opt",
        router_dominant_cause="sigma_drop",
    )
    assert out["value"] == 1
    assert "lambda_seq_used" in captured
    assert 0.05 <= float(captured["lambda_seq_used"]) <= 0.35
    assert "kernel_snapshot" in captured
    assert isinstance(captured["kernel_snapshot"], dict)
