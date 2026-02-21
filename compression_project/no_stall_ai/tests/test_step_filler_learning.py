from __future__ import annotations

import json
from pathlib import Path

import no_stall_ai.no_stall.codegen.step_filler_mini as sfm


def test_step_filler_learning_state_and_patch(monkeypatch, tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    monkeypatch.setattr(sfm, "_STATE_PATH", state_path)
    monkeypatch.setenv("NOSTALL_STEP_FILLER_GATEWAY", "0")

    # induce failure twice to increase failure counter
    def bad_runner(_: dict) -> dict:
        return {"value": "bad"}  # int expected

    for _ in range(2):
        sfm.fill_step_logic(
            node_id="node_x",
            intent="test",
            data={},
            context={"__mini_step_runner__": bad_runner},
            input_schema={},
            output_schema={"value": "int"},
            constraints=["value >= 0"],
            prev_nodes=[],
            next_nodes=[],
        )

    captured = {}

    def capture_runner(payload: dict) -> dict:
        captured["payload"] = payload
        return {"value": 1}

    out = sfm.fill_step_logic(
        node_id="node_x",
        intent="test",
        data={},
        context={"__mini_step_runner__": capture_runner},
        input_schema={},
        output_schema={"value": "int"},
        constraints=["value >= 0"],
        prev_nodes=[],
        next_nodes=[],
    )

    assert out["value"] == 1
    assert "prompt_patch" in captured["payload"]

    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert "failure_counts" in state
    assert "success_count" in state

