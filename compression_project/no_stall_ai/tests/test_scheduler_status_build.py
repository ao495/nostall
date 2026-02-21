from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_status import build_scheduler_status


def test_build_scheduler_status_from_snapshot(tmp_path: Path) -> None:
    snap = tmp_path / "tasks.json"
    out = tmp_path / "scheduler_status.json"
    snap.write_text(
        json.dumps(
            [
                {"name": "NoStall_A", "last_result": 0, "last_run_time": "2026-02-19T01:00:00", "next_run_time": "2026-02-20T01:00:00"},
                {"name": "NoStall_B", "last_result": 2, "last_run_time": "2026-02-19T01:30:00", "next_run_time": "2026-02-20T01:30:00"},
            ]
        ),
        encoding="utf-8",
    )

    build_scheduler_status(output_json=out, snapshot_json=snap)
    payload = json.loads(out.read_text(encoding="utf-8"))

    assert payload["summary"]["total"] == 2
    assert payload["summary"]["success"] == 1
    assert payload["summary"]["failed"] == 1
    assert payload["tasks"][0]["status"] == "success"
    assert payload["tasks"][1]["status"] == "failed"
