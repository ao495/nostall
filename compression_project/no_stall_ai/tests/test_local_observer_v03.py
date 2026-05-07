from __future__ import annotations

import json
import os
from pathlib import Path

from no_stall.observation.local_observer_v03 import (
    build_local_observer_v03,
    detect_latest_report_change_v03,
    render_local_observer_markdown_v03,
    write_local_observer_outputs_v03,
)


PHASE10_3_FIXED_DOC = """
## Status

- control_observation: fixed
- diagnostic_confirmation: fixed
- reproducibility: ensured via dataset, logs, and Codex diagnostic evidence

This completes Phase 10.3 control-observation freeze.
"""


def _write(path: Path, text: str = "{}") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _set_mtime(path: Path, epoch_seconds: int) -> None:
    os.utime(path, (epoch_seconds, epoch_seconds))


def test_detect_latest_report_change_true() -> None:
    change = detect_latest_report_change_v03(
        previous_latest_report_path="reports/local_observer_v01.md",
        current_latest_report_path="reports/local_observer_v02.md",
    )
    assert change["change_detected"] is True
    assert (
        change["change_summary"]
        == "latest report changed from reports/local_observer_v01.md to reports/local_observer_v02.md"
    )
    assert change["recommended_action"] == "refresh handoff_summary"


def test_detect_latest_report_change_false() -> None:
    change = detect_latest_report_change_v03(
        previous_latest_report_path="reports/local_observer_v02.md",
        current_latest_report_path="reports/local_observer_v02.md",
    )
    assert change["change_detected"] is False
    assert change["change_summary"] == "latest report unchanged: reports/local_observer_v02.md"
    assert change["recommended_action"] == "keep current handoff_summary"


def test_build_local_observer_v03_compares_previous_to_current(tmp_path: Path) -> None:
    phase_doc = _write(tmp_path / "phase.md", PHASE10_3_FIXED_DOC)
    current_report = _write(tmp_path / "reports" / "current.json")
    _set_mtime(current_report, 200)
    summary = build_local_observer_v03(
        previous_latest_report_path="reports/previous.json",
        phase_doc_path=phase_doc,
        state_paths=[],
        report_globs=[str(tmp_path / "reports" / "*.json")],
        git_status_lines=[],
    )
    assert summary["version"] == "local_observer_v03"
    assert summary["latest_report"]["path"] == current_report.as_posix()
    assert summary["previous_latest_report"] == "reports/previous.json"
    assert summary["change_detected"] is True
    assert summary["next_action"] == "local_observer_v03 change detection を確認する"
    assert summary["recommended_action"] == "refresh handoff_summary"


def test_build_local_observer_v03_reads_previous_summary(tmp_path: Path) -> None:
    phase_doc = _write(tmp_path / "phase.md", PHASE10_3_FIXED_DOC)
    current_report = _write(tmp_path / "reports" / "current.json")
    previous_summary = _write(
        tmp_path / "previous_summary.json",
        json.dumps({"latest_report": {"path": current_report.as_posix()}}, ensure_ascii=False),
    )
    summary = build_local_observer_v03(
        previous_summary_path=previous_summary,
        phase_doc_path=phase_doc,
        state_paths=[],
        report_globs=[str(tmp_path / "reports" / "*.json")],
        git_status_lines=[],
    )
    assert summary["previous_latest_report"] == current_report.as_posix()
    assert summary["change_detected"] is False
    assert summary["recommended_action"] == "keep current handoff_summary"


def test_handoff_summary_includes_change_detection(tmp_path: Path) -> None:
    phase_doc = _write(tmp_path / "phase.md", PHASE10_3_FIXED_DOC)
    _write(tmp_path / "reports" / "current.json")
    summary = build_local_observer_v03(
        previous_latest_report_path="reports/previous.json",
        phase_doc_path=phase_doc,
        state_paths=[],
        report_globs=[str(tmp_path / "reports" / "*.json")],
        git_status_lines=[],
    )
    assert "change_summary は latest report changed" in summary["handoff_summary"]
    assert "recommended_action は refresh handoff_summary" in summary["handoff_summary"]
    assert "次は local_observer_v03 change detection を確認する" in summary["handoff_summary"]


def test_render_markdown_includes_change_fields() -> None:
    markdown = render_local_observer_markdown_v03(
        {
            "current_status": "Phase 10.3 完全固定済み",
            "blocking_issue": "none",
            "next_action": "local_observer_v03 change detection を確認する",
            "last_observed_at": "2026-05-07T00:00:00+00:00",
            "latest_report": {"path": "reports/current.json"},
            "previous_latest_report": "reports/previous.json",
            "change_detected": True,
            "change_summary": "latest report changed from reports/previous.json to reports/current.json",
            "recommended_action": "refresh handoff_summary",
            "handoff_summary": "Phase 10.3 完全固定済み。",
        }
    )
    assert markdown.startswith("# local_observer_v03")
    assert "## Change Detection" in markdown
    assert "change_detected: true" in markdown
    assert "recommended_action: refresh handoff_summary" in markdown


def test_write_outputs_only_when_explicit_paths_are_given(tmp_path: Path) -> None:
    summary = {
        "current_status": "Phase 10.3 完全固定済み",
        "blocking_issue": "none",
        "next_action": "local_observer_v03 change detection を確認する",
        "last_observed_at": "2026-05-07T00:00:00+00:00",
        "latest_report": {"path": "reports/current.json"},
        "previous_latest_report": "reports/previous.json",
        "change_detected": True,
        "change_summary": "latest report changed from reports/previous.json to reports/current.json",
        "recommended_action": "refresh handoff_summary",
        "handoff_summary": "Phase 10.3 完全固定済み。",
    }
    write_local_observer_outputs_v03(summary)
    assert list(tmp_path.iterdir()) == []

    out_json = tmp_path / "observer.json"
    out_md = tmp_path / "observer.md"
    write_local_observer_outputs_v03(summary, out_json=out_json, out_md=out_md)
    assert json.loads(out_json.read_text(encoding="utf-8"))["change_detected"] is True
    assert "Change Detection" in out_md.read_text(encoding="utf-8")
