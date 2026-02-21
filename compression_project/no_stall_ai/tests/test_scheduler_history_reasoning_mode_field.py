from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_history import build_scheduler_history


def test_scheduler_history_writes_reasoning_mode_field(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    history = tmp_path / "scheduler_history.jsonl"

    status.write_text(json.dumps({"summary": {"failed": 0}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0}}), encoding="utf-8")
    plan.write_text(
        json.dumps(
            {
                "proposed_changes": [],
                "decision_trace": {
                    "reasoning_mode_selected": "fast",
                    "weighted_score": 0.42,
                    "final_shift_minutes": -15,
                },
            }
        ),
        encoding="utf-8",
    )

    build_scheduler_history(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        history_jsonl=history,
        keep_days=14,
        snapshot_date="2026-02-19",
    )

    lines = [x for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["reasoning_mode"] == "fast"
