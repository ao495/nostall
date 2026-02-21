from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.codegen.step_learning_recorder import record_step_learning_event


def test_step_learning_persists_unknown_cause_when_missing(tmp_path: Path) -> None:
    record_step_learning_event(
        node="node_x",
        mini_id="mini_step",
        strategy_mode="structure_opt",
        structure_route=["start", "node_x", "goal"],
        input_schema_ok=True,
        output_schema_ok=False,
        constraint_violations=[],
        success=False,
        raw_output="",
        safe_fallback_used=True,
        out_dir=tmp_path,
        router_dominant_cause=None,
    )
    f = next(tmp_path.glob("step_logic_metrics_*.jsonl"))
    row = json.loads(f.read_text(encoding="utf-8").strip().splitlines()[-1])
    assert row["router_dominant_cause"] == "unknown"

