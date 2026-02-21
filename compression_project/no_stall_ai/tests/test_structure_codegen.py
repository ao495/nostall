from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.structure_codegen import generate_code, generate_code_safe


def test_generate_code_creates_python_skeleton(tmp_path: Path) -> None:
    graph = {
        "nodes": [
            {"id": "start", "type": "Input", "intent": "Receive input"},
            {
                "id": "proc",
                "type": "Process",
                "intent": "Transform data",
                "constraints": ["sigma>=0.6", "api:json"],
            },
            {"id": "goal", "type": "Output", "intent": "Return result"},
        ],
        "edges": [
            {"id": "e1", "from": "start", "to": "proc", "type": "depends_on"},
            {"id": "e2", "from": "proc", "to": "goal", "type": "produces"},
        ],
        "start": "start",
        "goal": "goal",
    }
    route = {"path": ["start", "proc", "goal"], "avg_sigma": 0.81, "law_score": 0.77, "cost": 2.1}

    out_path = Path(generate_code(graph, structure_result=route, out_dir=tmp_path))
    assert out_path.exists()
    content = out_path.read_text(encoding="utf-8")
    assert "def run(data: Dict[str, Any]) -> Dict[str, Any]:" in content
    assert "def step_start" in content
    assert "def step_proc" in content
    assert "def step_goal" in content
    assert "constraints: sigma>=0.6, api:json" in content
    assert "depends_on: start -> proc" in content


def test_generate_code_safe_returns_none_for_invalid_graph(tmp_path: Path) -> None:
    assert generate_code_safe(None, out_dir=tmp_path) is None
    assert generate_code_safe({"nodes": []}, out_dir=tmp_path) is None

