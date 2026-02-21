from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def test_reasoning_mode_trace_written(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "scheduler_plan.json"

    status.write_text(json.dumps({"summary": {"failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retry_failed": 0}}), encoding="utf-8")
    history.write_text(
        json.dumps({"date": "2026-02-19", "evolution_reasoning_stability": "mid"}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    zero.write_text(json.dumps({"match_rate": 0.7}), encoding="utf-8")
    longi.write_text(
        json.dumps(
            {
                "drift": {"variance": [0.08]},
                "role_ratios": {"explorer": [0.34], "stabilizer": [0.33], "evaluator": [0.33]},
                "revision": {"applied": [0], "rejected": [0], "hold": [0]},
            }
        ),
        encoding="utf-8",
    )

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        history_jsonl=history,
        zero_api_json=zero,
        longitudinal_json=longi,
        output_json=out,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    trace = payload.get("decision_trace", {})
    assert trace.get("reasoning_mode_selected") == "stable"
    assert trace.get("reasoning_mode_reason") == "reasoning_stability=mid"

