from __future__ import annotations

import json
import sys
from pathlib import Path

from analysis.ui_failure_compare_v01 import _summarize_trace, main


REPO_ROOT = Path(__file__).resolve().parents[1]
TRACE_DIR = REPO_ROOT / "artifacts" / "trace_capture_v02"


def _load_trace(name: str):
    path = TRACE_DIR / name
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload, path


def test_summarize_trace_detects_identity_drift_phase():
    payload, path = _load_trace("dynamic_relabel_trace_v02.json")
    row = _summarize_trace(payload, path)

    assert row["failure_axis_signals"]["identity_drift"] is True
    assert row["failure_axis_signals"]["delayed_subtree"] is False
    assert row["failure_phase"] == "post-relabel"


def test_summarize_trace_detects_delayed_subtree_phase():
    payload, path = _load_trace("iframe_like_relabel_trace_v02.json")
    row = _summarize_trace(payload, path)

    assert row["failure_axis_signals"]["delayed_subtree"] is True
    assert row["semantic_wait_flag_subtree"] is True
    assert row["failure_phase"] == "post-wait"


def test_main_writes_compare_artifacts(tmp_path, monkeypatch):
    output_dir = tmp_path / "compare"
    input_a = TRACE_DIR / "duplicate_tab_trace_v02.json"
    input_b = TRACE_DIR / "dynamic_relabel_trace_v02.json"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "ui_failure_compare_v01",
            "--inputs",
            str(input_a),
            str(input_b),
            "--output-dir",
            str(output_dir),
        ],
    )

    rc = main()
    assert rc == 0

    summary_path = output_dir / "ui_failure_compare_summary_v01.json"
    table_path = output_dir / "ui_failure_compare_table_v01.csv"
    report_path = output_dir / "ui_failure_compare_report_v01.md"
    assert summary_path.exists()
    assert table_path.exists()
    assert report_path.exists()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["version"] == "ui_failure_compare_v01"
    assert summary["input_count"] == 2
    assert summary["status_counts"].get("success") == 2
