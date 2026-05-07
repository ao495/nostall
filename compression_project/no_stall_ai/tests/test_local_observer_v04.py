from __future__ import annotations

import json
from pathlib import Path

from no_stall.observation.local_observer_v04 import (
    build_local_observer_v04,
    read_mini_daemon_log_entries_v04,
    render_local_observer_markdown_v04,
    write_local_observer_outputs_v04,
)


def _row(
    *,
    timestamp: str,
    latest_report: str = "reports/local_observer_v01.json",
    change_detected: bool = False,
    change_summary: str = "latest report unchanged: reports/local_observer_v01.json",
    recommended_action: str = "keep current handoff_summary",
) -> dict:
    return {
        "timestamp": timestamp,
        "observer_version": "local_observer_v03",
        "current_status": "Phase 10.3 完全固定済み",
        "latest_report": latest_report,
        "change_detected": change_detected,
        "recommended_action": recommended_action,
        "change_summary": change_summary,
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def test_missing_log_returns_empty_resume(tmp_path: Path) -> None:
    summary = build_local_observer_v04(daemon_log_path=tmp_path / "missing.jsonl")
    assert summary["source"] == "mini_daemon_log"
    assert summary["resume_summary"] == "no mini daemon observation log available"
    assert summary["last_observed_at"] is None
    assert summary["entries_used"] == 0
    assert summary["recommended_action"] == "run mini_daemon_v02 once"


def test_reads_latest_one_entry(tmp_path: Path) -> None:
    log = tmp_path / "mini_daemon_log.jsonl"
    _write_jsonl(
        log,
        [
            _row(timestamp="2026-05-07T00:00:00+00:00", latest_report="reports/old.json"),
            _row(timestamp="2026-05-07T01:00:00+00:00", latest_report="reports/new.json"),
        ],
    )
    summary = build_local_observer_v04(daemon_log_path=log)
    assert summary["last_observed_at"] == "2026-05-07T01:00:00+00:00"
    assert summary["latest_report"] == "reports/new.json"
    assert summary["entries_used"] == 1


def test_reads_latest_n_entries(tmp_path: Path) -> None:
    log = tmp_path / "mini_daemon_log.jsonl"
    _write_jsonl(
        log,
        [
            _row(timestamp="2026-05-07T00:00:00+00:00", latest_report="reports/1.json"),
            _row(timestamp="2026-05-07T01:00:00+00:00", latest_report="reports/2.json"),
            _row(timestamp="2026-05-07T02:00:00+00:00", latest_report="reports/3.json"),
        ],
    )
    entries = read_mini_daemon_log_entries_v04(log, limit=2)
    assert [entry["latest_report"] for entry in entries] == [
        "reports/2.json",
        "reports/3.json",
    ]


def test_ignores_invalid_json_lines(tmp_path: Path) -> None:
    log = tmp_path / "mini_daemon_log.jsonl"
    log.write_text(
        "{bad-json\n"
        + json.dumps(_row(timestamp="2026-05-07T01:00:00+00:00"), ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    summary = build_local_observer_v04(daemon_log_path=log)
    assert summary["entries_used"] == 1
    assert summary["last_observed_at"] == "2026-05-07T01:00:00+00:00"


def test_resume_summary_uses_change_summary_and_action(tmp_path: Path) -> None:
    log = tmp_path / "mini_daemon_log.jsonl"
    _write_jsonl(
        log,
        [
            _row(
                timestamp="2026-05-07T01:00:00+00:00",
                change_detected=True,
                change_summary="latest report changed from old to new",
                recommended_action="refresh handoff_summary",
            )
        ],
    )
    summary = build_local_observer_v04(daemon_log_path=log)
    assert summary["resume_summary"] == (
        "latest report changed from old to new. refresh handoff_summary."
    )
    assert summary["change_detected"] is True


def test_render_markdown_includes_resume_fields() -> None:
    markdown = render_local_observer_markdown_v04(
        {
            "source": "mini_daemon_log",
            "resume_summary": "latest report unchanged. keep current handoff_summary.",
            "last_observed_at": "2026-05-07T01:00:00+00:00",
            "entries_used": 1,
            "latest_report": "reports/latest.json",
            "change_detected": False,
            "recommended_action": "keep current handoff_summary",
        }
    )
    assert markdown.startswith("# local_observer_v04")
    assert "resume_summary: latest report unchanged" in markdown
    assert "entries_used: 1" in markdown


def test_write_outputs_only_when_explicit_paths_are_given(tmp_path: Path) -> None:
    summary = {
        "source": "mini_daemon_log",
        "resume_summary": "latest report unchanged. keep current handoff_summary.",
        "last_observed_at": "2026-05-07T01:00:00+00:00",
        "entries_used": 1,
        "latest_report": "reports/latest.json",
        "change_detected": False,
        "recommended_action": "keep current handoff_summary",
    }
    write_local_observer_outputs_v04(summary)
    assert list(tmp_path.iterdir()) == []

    out_json = tmp_path / "observer.json"
    out_md = tmp_path / "observer.md"
    write_local_observer_outputs_v04(summary, out_json=out_json, out_md=out_md)
    assert json.loads(out_json.read_text(encoding="utf-8"))["source"] == "mini_daemon_log"
    assert "local_observer_v04" in out_md.read_text(encoding="utf-8")
