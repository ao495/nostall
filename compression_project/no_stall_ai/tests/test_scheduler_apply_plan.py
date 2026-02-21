from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_apply_plan import apply_scheduler_plan_guarded


def test_scheduler_apply_guard_blocks_when_conditions_not_met(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    zero = tmp_path / "zero_api_daily_stats.json"
    out = tmp_path / "scheduler_apply_result.json"

    plan.write_text(
        json.dumps(
            {
                "proposed_changes": [
                    {"task": "NoStall_A", "recommended_time": "16:10", "shift_minutes": -15},
                ]
            }
        ),
        encoding="utf-8",
    )
    status.write_text(json.dumps({"summary": {"failed": 1}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retry_failed": 0}}), encoding="utf-8")
    zero.write_text(json.dumps({"zero_api_summary": {"avg_confidence": 0.70}}), encoding="utf-8")

    apply_scheduler_plan_guarded(
        plan_json=plan,
        status_json=status,
        heal_json=heal,
        zero_api_json=zero,
        output_json=out,
        simulate=True,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["decision"] == "hold"
    assert payload["summary"]["applied_count"] == 0


def test_scheduler_apply_only_plus_minus_15_once_per_day(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    zero = tmp_path / "zero_api_daily_stats.json"
    out = tmp_path / "scheduler_apply_result.json"

    plan.write_text(
        json.dumps(
            {
                "proposed_changes": [
                    {"task": "NoStall_A", "recommended_time": "16:10", "shift_minutes": -15},
                    {"task": "NoStall_B", "recommended_time": "17:00", "shift_minutes": 30},
                ]
            }
        ),
        encoding="utf-8",
    )
    status.write_text(json.dumps({"summary": {"failed": 0}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retry_failed": 0}}), encoding="utf-8")
    zero.write_text(json.dumps({"zero_api_summary": {"avg_confidence": 0.80}}), encoding="utf-8")

    apply_scheduler_plan_guarded(
        plan_json=plan,
        status_json=status,
        heal_json=heal,
        zero_api_json=zero,
        output_json=out,
        simulate=True,
    )
    first = json.loads(out.read_text(encoding="utf-8"))
    assert first["summary"]["applied_count"] == 1
    assert any(x["task"] == "NoStall_B" and x["reason"] == "shift_out_of_guard_range" for x in first["skipped"])

    # same-day second run should skip already applied task
    apply_scheduler_plan_guarded(
        plan_json=plan,
        status_json=status,
        heal_json=heal,
        zero_api_json=zero,
        output_json=out,
        simulate=True,
    )
    second = json.loads(out.read_text(encoding="utf-8"))
    assert second["summary"]["applied_count"] == 0
    assert any(x["task"] == "NoStall_A" and x["reason"] == "already_applied_today" for x in second["skipped"])
