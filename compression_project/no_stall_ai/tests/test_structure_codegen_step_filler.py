from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.step_filler_mini import fill_step_logic
from no_stall_ai.no_stall.codegen.structure_codegen import generate_code


def test_fill_step_logic_returns_typed_defaults() -> None:
    out = fill_step_logic(
        node_id="node_x",
        intent="build output",
        data={"value": 3},
        context={},
        input_schema={"value": "int"},
        output_schema={"result": "dict", "value": "int", "flag": "bool"},
        constraints=[],
        prev_nodes=["start"],
        next_nodes=["goal"],
    )
    assert isinstance(out, dict)
    assert out["value"] == 3
    assert isinstance(out["result"], dict)
    assert out["flag"] is False


def test_generated_step_uses_mini_filler_with_fallback(tmp_path: Path) -> None:
    graph = {
        "nodes": [
            {"id": "start", "type": "Input", "intent": "input"},
            {
                "id": "step_a",
                "type": "Process",
                "intent": "fill logic",
                "io_schema": {"output": {"value": "int"}},
                "constraints": ["value >= 0"],
            },
            {"id": "goal", "type": "Output", "intent": "output"},
        ],
        "edges": [
            {"id": "e1", "from": "start", "to": "step_a", "type": "depends_on"},
            {"id": "e2", "from": "step_a", "to": "goal", "type": "produces"},
        ],
        "start": "start",
        "goal": "goal",
    }

    out_path = Path(generate_code(graph, structure_result={"path": ["start", "step_a", "goal"]}, out_dir=tmp_path))
    content = out_path.read_text(encoding="utf-8")
    assert "def _run_step_with_mini(" in content
    assert "mini_result = _run_step_with_mini(" in content
    assert "if isinstance(mini_result, dict):" in content


def test_fill_step_logic_uses_context_runner_and_validates_schema() -> None:
    def runner(payload: dict) -> dict:
        assert payload["node_id"] == "node_y"
        return {"value": 11, "flag": True}

    out = fill_step_logic(
        node_id="node_y",
        intent="test runner",
        data={},
        context={"__mini_step_runner__": runner},
        input_schema={},
        output_schema={"value": "int", "flag": "bool"},
        constraints=[],
        prev_nodes=[],
        next_nodes=[],
        structure_route=["start", "node_y", "goal"],
        strategy_mode="research_opt",
    )
    assert out == {"value": 11, "flag": True}


def test_fill_step_logic_falls_back_when_runner_output_invalid(monkeypatch) -> None:
    monkeypatch.setenv("NOSTALL_STEP_FILLER_GATEWAY", "0")

    def bad_runner(_: dict) -> dict:
        return {"value": "bad"}  # int expected

    out = fill_step_logic(
        node_id="node_z",
        intent="invalid output fallback",
        data={},
        context={"__mini_step_runner__": bad_runner},
        input_schema={},
        output_schema={"value": "int"},
        constraints=[],
        prev_nodes=[],
        next_nodes=[],
    )
    assert out == {"value": 0}
