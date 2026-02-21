from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_self_heal import run_scheduler_self_heal


def test_scheduler_self_heal_retries_once_per_task_per_day(tmp_path: Path) -> None:
    status_json = tmp_path / "scheduler_status.json"
    heal_json = tmp_path / "scheduler_heal_result.json"
    sim_json = tmp_path / "sim.json"

    status_json.write_text(
        json.dumps(
            {
                "tasks": [
                    {"name": "NoStall_A", "status": "failed", "last_result": 1},
                    {"name": "NoStall_B", "status": "success", "last_result": 0},
                ],
                "summary": {"total": 2, "success": 1, "failed": 1},
            }
        ),
        encoding="utf-8",
    )
    sim_json.write_text(json.dumps({"task_results": {"NoStall_A": 0}}), encoding="utf-8")

    run_scheduler_self_heal(
        status_json=status_json,
        output_json=heal_json,
        simulated_results_json=sim_json,
    )
    first = json.loads(heal_json.read_text(encoding="utf-8"))
    assert first["summary"]["retried"] == 1
    assert first["summary"]["retry_success"] == 1

    run_scheduler_self_heal(
        status_json=status_json,
        output_json=heal_json,
        simulated_results_json=sim_json,
    )
    second = json.loads(heal_json.read_text(encoding="utf-8"))
    assert second["summary"]["retried"] == 0
    assert second["summary"]["skipped_already_retried_today"] == 1


def test_scheduler_self_heal_respects_max_retries_per_task(tmp_path: Path) -> None:
    status_json = tmp_path / "scheduler_status.json"
    heal_json = tmp_path / "scheduler_heal_result.json"
    sim_json = tmp_path / "sim.json"

    status_json.write_text(
        json.dumps(
            {
                "tasks": [
                    {"name": "NoStall_A", "status": "failed", "last_result": 1},
                ],
                "summary": {"total": 1, "success": 0, "failed": 1},
            }
        ),
        encoding="utf-8",
    )
    sim_json.write_text(json.dumps({"task_results": {"NoStall_A": 1}}), encoding="utf-8")

    run_scheduler_self_heal(
        status_json=status_json,
        output_json=heal_json,
        simulated_results_json=sim_json,
        max_retries_per_task=2,
    )
    first = json.loads(heal_json.read_text(encoding="utf-8"))
    assert first["summary"]["retried"] == 1
    assert first["summary"]["max_retries_per_task"] == 2

    run_scheduler_self_heal(
        status_json=status_json,
        output_json=heal_json,
        simulated_results_json=sim_json,
        max_retries_per_task=2,
    )
    second = json.loads(heal_json.read_text(encoding="utf-8"))
    assert second["summary"]["retried"] == 1

    run_scheduler_self_heal(
        status_json=status_json,
        output_json=heal_json,
        simulated_results_json=sim_json,
        max_retries_per_task=2,
    )
    third = json.loads(heal_json.read_text(encoding="utf-8"))
    assert third["summary"]["retried"] == 0
    assert third["summary"]["skipped_already_retried_today"] == 1
