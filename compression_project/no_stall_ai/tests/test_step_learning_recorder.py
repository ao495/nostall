from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.codegen.step_learning_recorder import record_step_learning_event


def test_step_learning_recorder_writes_expected_schema(tmp_path: Path) -> None:
    event = record_step_learning_event(
        node="node_a",
        mini_id="mini_step_filler",
        strategy_mode="research_opt",
        structure_route=["start", "node_a", "goal"],
        input_schema_ok=True,
        output_schema_ok=False,
        constraint_violations=["len(input.items) > 0"],
        success=False,
        raw_output={"value": "bad"},
        safe_fallback_used=True,
        out_dir=tmp_path,
        mini_error=None,
        metrics={"sigma_before": 0.9, "sigma_after": 0.7, "law_score": 0.5, "cost": 0.2},
        kernel_snapshot={
            "law_bias": {"drift_correction_law": 0.12},
            "rule": "r_drift_stabilize",
            "constraints": {"max_runtime_ms": True},
            "reward_detail_mix": {"success": 0.8, "drift_penalty": -0.2},
        },
    )
    assert event["node"] == "node_a"
    assert event["failure_type"] in {"output_schema_mismatch", "constraint_violation", "mini_invalid_output"}

    files = sorted(tmp_path.glob("step_logic_metrics_*.jsonl"))
    assert files
    row = json.loads(files[0].read_text(encoding="utf-8").strip().splitlines()[-1])
    assert row["strategy_mode"] == "research_opt"
    assert "metrics" in row
    assert "sigma_after" in row["metrics"]
    assert row["kernel_law_bias_used"]["drift_correction_law"] == 0.12
    assert row["kernel_rule_selected"] == "r_drift_stabilize"
    assert row["kernel_constraints_applied"]["max_runtime_ms"] is True
    assert row["kernel_reward_signal"]["success"] == 0.8


def test_step_learning_recorder_has_kernel_fields_without_snapshot(tmp_path: Path) -> None:
    event = record_step_learning_event(
        node="node_b",
        mini_id="mini_step_filler",
        strategy_mode="default",
        structure_route=["start", "node_b", "goal"],
        input_schema_ok=True,
        output_schema_ok=True,
        constraint_violations=[],
        success=True,
        raw_output={"value": "ok"},
        safe_fallback_used=False,
        out_dir=tmp_path,
    )
    assert "kernel_law_bias_used" in event
    assert "kernel_rule_selected" in event
    assert "kernel_constraints_applied" in event
    assert "kernel_reward_signal" in event
    assert isinstance(event["kernel_law_bias_used"], dict)
    assert isinstance(event["kernel_constraints_applied"], dict)
    assert isinstance(event["kernel_reward_signal"], dict)
