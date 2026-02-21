from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.codegen.step_learning_recorder import record_step_learning_event


def test_patch_strategy_persistence(tmp_path: Path) -> None:
    record_step_learning_event(
        node="n1",
        mini_id="m1",
        strategy_mode="research_opt",
        structure_route=["start", "n1", "goal"],
        input_schema_ok=True,
        output_schema_ok=True,
        constraint_violations=[],
        success=True,
        raw_output={"x": 1},
        safe_fallback_used=False,
        out_dir=tmp_path,
        patch_strategy="schema_clamp",
        patch_applied=True,
    )
    f = next(tmp_path.glob("step_logic_metrics_*.jsonl"))
    row = json.loads(f.read_text(encoding="utf-8").strip().splitlines()[-1])
    assert row["patch_strategy"] == "schema_clamp"
    assert row["patch_applied"] is True

