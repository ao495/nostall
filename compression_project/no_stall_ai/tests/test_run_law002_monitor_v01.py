from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_run_law002_monitor_v01(tmp_path: Path) -> None:
    src = tmp_path / "integration_test_sample.json"
    src.write_text(
        json.dumps(
            {
                "failed": 3,
                "total_tests": 6,
                "skipped": 0,
            }
        ),
        encoding="utf-8",
    )
    out_json = tmp_path / "law002_last.json"
    out_jsonl = tmp_path / "law002_events.jsonl"

    cmd = [
        sys.executable,
        "scripts/run_law002_monitor_v01.py",
        "--input-json",
        str(src),
        "--threshold",
        "0.3",
        "--output-json",
        str(out_json),
        "--append-jsonl",
        str(out_jsonl),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["law_id"] == "LAW-002"
    assert payload["matched"] is True
    assert payload["failed_ratio"] == 0.5
    assert out_jsonl.exists()
