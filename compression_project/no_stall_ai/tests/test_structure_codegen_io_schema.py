from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.structure_codegen import generate_code


def test_io_schema_generates_typed_dict_and_step_annotations(tmp_path: Path) -> None:
    graph = {
        "nodes": [
            {"id": "start", "type": "Input", "intent": "input"},
            {
                "id": "node_x",
                "type": "Process",
                "intent": "typed process",
                "io_schema": {
                    "input": {
                        "score": "float",
                        "items": "List[str]",
                    },
                    "output": {
                        "result": "dict",
                        "value": "int",
                    },
                },
            },
            {"id": "goal", "type": "Output", "intent": "output"},
        ],
        "edges": [
            {"id": "e1", "from": "start", "to": "node_x", "type": "depends_on"},
            {"id": "e2", "from": "node_x", "to": "goal", "type": "produces"},
        ],
        "start": "start",
        "goal": "goal",
    }
    structure_result = {"path": ["start", "node_x", "goal"]}

    out_path = Path(generate_code(graph, structure_result=structure_result, out_dir=tmp_path))
    content = out_path.read_text(encoding="utf-8")

    assert "class NodeXInputModel(TypedDict, total=False):" in content
    assert "score: float" in content
    assert "items: List[str]" in content
    assert "class NodeXOutputModel(TypedDict, total=False):" in content
    assert "result: Dict[str, Any]" in content
    assert "value: int" in content
    assert "def step_node_x(data: NodeXInputModel, context: Dict[str, Any]) -> NodeXOutputModel:" in content

