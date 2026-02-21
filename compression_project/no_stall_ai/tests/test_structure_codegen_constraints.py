from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.structure_codegen import generate_code


def test_constraints_generate_runtime_guards(tmp_path: Path) -> None:
    graph = {
        "nodes": [
            {"id": "start", "type": "Input", "intent": "input"},
            {
                "id": "process",
                "type": "Process",
                "intent": "process",
                "constraints": [
                    "min_confidence >= 0.7",
                    "len(input.items) > 0",
                    "input.x in range(0, 10)",
                    "output is dict",
                    "requires: law_abc123",
                    "output must satisfy type schema",
                    "custom_unknown_format",
                ],
            },
            {"id": "goal", "type": "Output", "intent": "output"},
        ],
        "edges": [
            {"id": "e1", "from": "start", "to": "process", "type": "depends_on"},
            {"id": "e2", "from": "process", "to": "goal", "type": "produces"},
        ],
        "start": "start",
        "goal": "goal",
    }

    out_path = Path(generate_code(graph, structure_result={"path": ["start", "process", "goal"]}, out_dir=tmp_path))
    content = out_path.read_text(encoding="utf-8")

    assert "if not (_is_number(_get_path(data, context, 'min_confidence'))" in content
    assert "if not (_safe_len(_get_path(data, context, 'input.items')) > 0):" in content
    assert "if not (_is_number(_get_path(data, context, 'input.x')) and int(_get_path(data, context, 'input.x')) in range(0, 10)):" in content
    assert "if not isinstance(_get_path(data, context, 'output'), dict):" in content
    assert "# Law constraint (non-runtime): requires: law_abc123" in content
    assert "# TODO: schema constraint (non-runtime): output must satisfy type schema" in content
    assert "# TODO: unresolved constraint: custom_unknown_format" in content

