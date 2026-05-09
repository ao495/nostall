from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from no_stall.observation.local_observer_v05 import (
    assess_observer_confidence_v05,
    build_local_observer_v05,
    detect_commit_drift_v05,
    extract_lineage_token_v05,
    render_local_observer_markdown_v05,
)


NOW = datetime(2026, 5, 7, 2, 0, tzinfo=timezone.utc)


def _row(
    *,
    timestamp: str,
    latest_report: str = "reports/local_observer_v05.json",
) -> dict:
    return {
        "timestamp": timestamp,
        "observer_version": "local_observer_v04",
        "current_status": "Resident Layer available",
        "latest_report": latest_report,
        "change_detected": False,
        "recommended_action": "keep current handoff_summary",
        "change_summary": f"latest report unchanged: {latest_report}",
    }


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
        encoding="utf-8",
    )


def test_build_local_observer_v05_reports_high_confidence(tmp_path: Path) -> None:
    log = tmp_path / "mini_daemon_log.jsonl"
    handoff = tmp_path / "handoff.json"
    _write_jsonl(
        log,
        [
            _row(timestamp="2026-05-07T00:00:00+00:00"),
            _row(timestamp="2026-05-07T01:00:00+00:00"),
            _row(timestamp="2026-05-07T01:30:00+00:00"),
        ],
    )
    handoff.write_text(
        json.dumps({"handoff_summary": "次は resume_command_v07 を確認する。"}),
        encoding="utf-8",
    )
    summary = build_local_observer_v05(
        root_path=tmp_path,
        daemon_log_path=log,
        handoff_report_path=handoff,
        entry_limit=3,
        latest_commit_subject="feat: add resume command v07 pretty summary",
        now=NOW,
    )
    assert summary["version"] == "local_observer_v05"
    assert summary["entries_used"] == 3
    assert summary["confidence"] == "high"
    assert summary["confidence_reason"] == "entries_used=3, recent daemon log, no commit drift"
    assert summary["confidence_inputs"]["commit_drift"] is False


def test_assess_confidence_low_when_no_entries_and_drift_unknown() -> None:
    confidence = assess_observer_confidence_v05(
        {"entries_used": 0, "last_observed_at": None},
        handoff_summary=None,
        latest_commit_subject=None,
        now=NOW,
    )
    assert confidence["confidence"] == "low"
    assert confidence["confidence_reason"] == (
        "entries_used=0, daemon log age unknown, commit drift unknown"
    )


def test_assess_confidence_med_when_single_recent_entry_without_drift() -> None:
    confidence = assess_observer_confidence_v05(
        {"entries_used": 1, "last_observed_at": "2026-05-07T01:59:00+00:00"},
        handoff_summary="resume_command_v07",
        latest_commit_subject="feat: add resume command v07 pretty summary",
        now=NOW,
    )
    assert confidence["confidence"] == "med"


def test_detect_commit_drift_from_lineage_tokens() -> None:
    assert detect_commit_drift_v05(
        handoff_summary="次は local_observer_v01 PoC",
        latest_commit_subject="feat: add resume command v07 pretty summary",
    ) is True
    assert detect_commit_drift_v05(
        handoff_summary="resume_command_v07",
        latest_commit_subject="feat: add resume command v07 pretty summary",
    ) is False


def test_extract_lineage_token_v05_normalizes_subjects() -> None:
    assert extract_lineage_token_v05("feat: add resume command v07 pretty summary") == (
        "resume_command_v07"
    )
    assert extract_lineage_token_v05("local_observer_v05 PoC") == "local_observer_v05"


def test_render_markdown_includes_confidence() -> None:
    markdown = render_local_observer_markdown_v05(
        {
            "source": "mini_daemon_log",
            "resume_summary": "latest report unchanged. keep current handoff_summary.",
            "last_observed_at": "2026-05-07T01:00:00+00:00",
            "entries_used": 3,
            "confidence": "high",
            "confidence_reason": "entries_used=3, recent daemon log, no commit drift",
            "recommended_action": "keep current handoff_summary",
        }
    )
    assert markdown.startswith("# local_observer_v05")
    assert "confidence: high" in markdown
