from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def test_run_law001_dashboard_v01(tmp_path: Path) -> None:
    src = tmp_path / "integration_test_sample.json"
    src.write_text(
        json.dumps(
            {
                "success_rate": 100.0,
                "test_results": [
                    {"result": {"statistics": {"total_operations": 0}}},
                    {"result": {"statistics": {"total_operations": 0}}},
                ],
            }
        ),
        encoding="utf-8",
    )
    out_json = tmp_path / "law001_last.json"
    out_md = tmp_path / "law001_last.md"

    cmd = [
        sys.executable,
        "scripts/run_law001_dashboard_v01.py",
        "--input-json",
        str(src),
        "--threshold",
        "0.9",
        "--output-json",
        str(out_json),
        "--output-md",
        str(out_md),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["law_id"] == "LAW-001"
    assert payload["matched"] is True
    assert payload["total_operations"] == 0
    assert out_md.exists()
    assert "GREEN_WITHOUT_OPERATIONS" in out_md.read_text(encoding="utf-8")
