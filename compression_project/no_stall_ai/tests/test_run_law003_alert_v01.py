from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_run_law003_alert_v01(tmp_path: Path) -> None:
    src = tmp_path / "after_merge_heal.json"
    src.write_text(
        json.dumps(
            {
                "summary": {
                    "failed_total": 4,
                    "retry_success": 4,
                    "retry_failed": 0,
                }
            }
        ),
        encoding="utf-8",
    )
    out_json = tmp_path / "law003_last.json"
    out_jsonl = tmp_path / "law_alert_events.jsonl"

    cmd = [
        sys.executable,
        "scripts/run_law003_alert_v01.py",
        "--input-json",
        str(src),
        "--output-json",
        str(out_json),
        "--append-jsonl",
        str(out_jsonl),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["law_id"] == "LAW-003"
    assert payload["matched"] is True
    assert payload["input_summary"]["failed_total"] == 4
    assert out_jsonl.exists()
    lines = out_jsonl.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
