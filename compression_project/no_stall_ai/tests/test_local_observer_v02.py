from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from no_stall.observation.local_observer_v02 import (
    build_local_observer_v02,
    collect_freshness_v02,
    render_local_observer_markdown_v02,
    select_latest_report_v02,
    write_local_observer_outputs_v02,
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


def test_collect_freshness_reads_state_and_reports(tmp_path: Path) -> None:
    state = _write(tmp_path / "state.json")
    report = _write(tmp_path / "reports" / "a_report.json")
    observations = collect_freshness_v02(
        state_paths=[state],
        report_globs=[str(tmp_path / "reports" / "*_report.json")],
    )
    assert {item["kind"] for item in observations} == {"state", "report"}
    assert {item["path"] for item in observations} == {state.as_posix(), report.as_posix()}


def test_select_latest_report_ignores_newer_state(tmp_path: Path) -> None:
    state = _write(tmp_path / "state.json")
    old_report = _write(tmp_path / "reports" / "old_report.json")
    new_report = _write(tmp_path / "reports" / "new_report.json")
    _set_mtime(old_report, 100)
    _set_mtime(new_report, 200)
    _set_mtime(state, 300)
    observations = collect_freshness_v02(
        state_paths=[state],
        report_globs=[str(tmp_path / "reports" / "*_report.json")],
    )
    latest = select_latest_report_v02(observations)
    assert latest is not None
    assert latest["path"] == new_report.as_posix()


def test_build_local_observer_v02_outputs_last_observed_at(tmp_path: Path) -> None:
    phase_doc = _write(tmp_path / "phase.md", PHASE10_3_FIXED_DOC)
    report = _write(tmp_path / "reports" / "phase10_report.json")
    _set_mtime(report, 200)
    summary = build_local_observer_v02(
        phase_doc_path=phase_doc,
        state_paths=[],
        report_globs=[str(tmp_path / "reports" / "*.json")],
        git_status_lines=[],
    )
    assert summary["version"] == "local_observer_v02"
    assert summary["current_status"] == "Phase 10.3 完全固定済み"
    assert summary["next_action"] == "local_observer_v02 report freshness detection を確認する"
    assert summary["latest_report"]["path"] == report.as_posix()
    assert summary["last_observed_at"] == datetime.fromtimestamp(
        200,
        tz=timezone.utc,
    ).isoformat()


def test_handoff_summary_is_regenerated_with_latest_report(tmp_path: Path) -> None:
    phase_doc = _write(tmp_path / "phase.md", PHASE10_3_FIXED_DOC)
    report = _write(tmp_path / "reports" / "latest.json")
    summary = build_local_observer_v02(
        phase_doc_path=phase_doc,
        state_paths=[],
        report_globs=[str(tmp_path / "reports" / "*.json")],
        git_status_lines=[],
    )
    assert "最新reportは" in summary["handoff_summary"]
    assert report.as_posix() in summary["handoff_summary"]
    assert "last_observed_at" in summary["handoff_summary"]


def test_write_outputs_only_when_explicit_paths_are_given(tmp_path: Path) -> None:
    summary = {
        "current_status": "Phase 10.3 完全固定済み",
        "blocking_issue": "none",
        "next_action": "local_observer_v02 continuation",
        "last_observed_at": "2026-05-07T00:00:00+00:00",
        "latest_report": {"path": "reports/example.json"},
        "handoff_summary": "Phase 10.3 完全固定済み。",
    }
    write_local_observer_outputs_v02(summary)
    assert list(tmp_path.iterdir()) == []

    out_json = tmp_path / "observer.json"
    out_md = tmp_path / "observer.md"
    write_local_observer_outputs_v02(summary, out_json=out_json, out_md=out_md)
    assert json.loads(out_json.read_text(encoding="utf-8"))["latest_report"]["path"]
    assert "last_observed_at" in out_md.read_text(encoding="utf-8")


def test_render_markdown_includes_freshness_fields() -> None:
    markdown = render_local_observer_markdown_v02(
        {
            "current_status": "Phase 10.3 完全固定済み",
            "blocking_issue": "none",
            "next_action": "local_observer_v02 continuation",
            "last_observed_at": "2026-05-07T00:00:00+00:00",
            "latest_report": {"path": "reports/example.json"},
            "handoff_summary": "Phase 10.3 完全固定済み。",
        }
    )
    assert "latest_report: reports/example.json" in markdown
    assert "last_observed_at: 2026-05-07T00:00:00+00:00" in markdown
