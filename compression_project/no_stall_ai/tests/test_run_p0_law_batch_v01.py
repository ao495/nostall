from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_run_p0_law_batch_v01(tmp_path: Path) -> None:
    integration_json = tmp_path / "integration_test.json"
    integration_json.write_text(
        json.dumps(
            {
                "failed": 3,
                "total_tests": 6,
                "skipped": 0,
                "success_rate": 100.0,
                "test_results": [
                    {"result": {"statistics": {"total_operations": 0}}},
                ],
            }
        ),
        encoding="utf-8",
    )
    heal_json = tmp_path / "after_merge_heal.json"
    heal_json.write_text(
        json.dumps({"summary": {"failed_total": 4, "retry_success": 4, "retry_failed": 0}}),
        encoding="utf-8",
    )

    law001_json = tmp_path / "law001_last.json"
    law001_md = tmp_path / "law001_last.md"
    law002_json = tmp_path / "law002_last.json"
    law002_events = tmp_path / "law_monitor_events.jsonl"
    law003_json = tmp_path / "law003_last.json"
    law003_events = tmp_path / "law_alert_events.jsonl"
    summary_json = tmp_path / "p0_batch_last.json"
    summary_md = tmp_path / "p0_batch_last.md"
    history_jsonl = tmp_path / "p0_batch_history.jsonl"

    cmd = [
        sys.executable,
        "scripts/run_p0_law_batch_v01.py",
        "--batch-id",
        "P0-batch-test",
        "--law001-input-json",
        str(integration_json),
        "--law002-input-json",
        str(integration_json),
        "--law003-input-json",
        str(heal_json),
        "--law001-output-json",
        str(law001_json),
        "--law001-output-md",
        str(law001_md),
        "--law002-output-json",
        str(law002_json),
        "--law002-append-jsonl",
        str(law002_events),
        "--law003-output-json",
        str(law003_json),
        "--law003-append-jsonl",
        str(law003_events),
        "--output-json",
        str(summary_json),
        "--output-md",
        str(summary_md),
        "--append-history-jsonl",
        str(history_jsonl),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

    summary = json.loads(summary_json.read_text(encoding="utf-8"))
    assert summary["batch_id"] == "P0-batch-test"
    assert summary["total_laws"] == 3
    assert summary["matched_count"] == 3
    assert set(summary["matched_laws"]) == {"LAW-001", "LAW-002", "LAW-003"}
    assert "artifacts" in summary
    assert len(summary["results"]) == 3
    by_law = {row["law_id"]: row for row in summary["results"]}
    assert by_law["LAW-001"]["discovery_id"] == "DSC-001"
    assert by_law["LAW-002"]["discovery_id"] == "DSC-003"
    assert by_law["LAW-003"]["discovery_id"] == "DSC-002"
    assert by_law["LAW-001"]["promotion_state"] == "promoted_to_law"
    assert by_law["LAW-002"]["promotion_state"] == "promoted_to_law"
    assert by_law["LAW-003"]["promotion_state"] == "promoted_to_law"
    assert by_law["LAW-001"]["ticket_id"] == "TICKET-002"
    assert by_law["LAW-002"]["ticket_id"] == "TICKET-001"
    assert by_law["LAW-003"]["ticket_id"] == "TICKET-003"
    assert summary_md.exists()
    assert history_jsonl.exists()
    history_lines = history_jsonl.read_text(encoding="utf-8").strip().splitlines()
    assert len(history_lines) == 1
