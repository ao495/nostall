from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.parallel.structure_codegen_hook import attach_structure_codegen


def test_attach_structure_codegen_writes_path_to_payload(tmp_path: Path) -> None:
    ultra_payload: dict[str, object] = {
        "structure_strategy_mode": "research_opt",
        "router_selected_mode": "robust_opt",
        "router_reason": "dominant sigma_drop",
    }
    selected_mode_entry = {
        "mode": "OS-A",
        "structure_graph": {
            "nodes": [
                {"id": "start", "type": "Input", "intent": "input"},
                {"id": "goal", "type": "Output", "intent": "output"},
            ],
            "edges": [{"id": "e1", "from": "start", "to": "goal", "type": "produces"}],
            "start": "start",
            "goal": "goal",
        },
        "structure_result": {
            "path": ["start", "goal"],
            "avg_sigma": 0.8,
            "law_score": 0.7,
            "cost": 1.1,
            "drift_after": 0.2,
            "success": True,
        },
    }

    result = attach_structure_codegen(ultra_payload, selected_mode_entry, out_dir=str(tmp_path))
    assert result["codegen_generated"] is True
    output_path = Path(str(result["codegen_output_path"]))
    assert output_path.exists()
    assert output_path.suffix == ".py"

