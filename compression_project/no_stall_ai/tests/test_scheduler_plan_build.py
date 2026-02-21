from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def test_scheduler_plan_generates_proposals(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "scheduler_plan.json"

    status.write_text(
        json.dumps(
            {
                "tasks": [
                    {"name": "NoStall_ZeroAPIDashboard", "next_run_time": "2026-02-20T16:25:00", "status": "success"},
                    {"name": "NoStall_KernelRevision", "next_run_time": "2026-02-20T16:30:00", "status": "success"},
                    {"name": "NoStall_KernelLongitudinal", "next_run_time": "2026-02-20T16:45:00", "status": "success"},
                ],
                "summary": {"total": 3, "success": 3, "failed": 0},
            }
        ),
        encoding="utf-8",
    )
    heal.write_text(json.dumps({"summary": {"retry_failed": 0}}), encoding="utf-8")
    zero.write_text(json.dumps({"match_rate": 0.55}), encoding="utf-8")
    longi.write_text(
        json.dumps(
            {
                "drift": {"variance": [0.05, 0.12]},
                "role_ratios": {"explorer": [0.50], "stabilizer": [0.25], "evaluator": [0.25]},
                "revision": {"applied": [2, 1], "rejected": [1], "hold": [1]},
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

    assert payload["mode"] == "proposal_only"
    assert len(payload["proposed_changes"]) == 3
    assert any(c["task"] == "NoStall_KernelRevision" for c in payload["proposed_changes"])
