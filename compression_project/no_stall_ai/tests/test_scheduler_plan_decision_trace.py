from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def test_scheduler_plan_contains_decision_trace(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "scheduler_plan.json"

    status.write_text(
        json.dumps({"summary": {"failed": 1}, "tasks": []}),
        encoding="utf-8",
    )
    heal.write_text(json.dumps({"summary": {"retry_failed": 1}}), encoding="utf-8")
    zero.write_text(json.dumps({"match_rate": 0.5}), encoding="utf-8")
    longi.write_text(
        json.dumps(
            {
                "drift": {"variance": [0.2]},
                "role_ratios": {"explorer": [0.6], "stabilizer": [0.2], "evaluator": [0.2]},
                "revision": {"applied": [3], "rejected": [1], "hold": [1]},
            }
        ),
        encoding="utf-8",
    )

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        zero_api_json=zero,
        longitudinal_json=longi,
        output_json=out,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    trace = payload.get("decision_trace", {})
    assert isinstance(trace, dict)
    assert "weights" in trace
    assert "components" in trace
    assert "weighted_score" in trace
    assert "final_shift_minutes" in trace
    assert "sensor_stability_score" in trace
