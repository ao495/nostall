from __future__ import annotations

from no_stall.observation.resume_command_v02 import (
    build_resume_command_from_sources_v02,
    pick_resume_token_v02,
)


def test_resume_command_v02_detects_stale_handoff_against_latest_commit() -> None:
    summary = build_resume_command_from_sources_v02(
        observer={
            "source": "mini_daemon_log",
            "resume_summary": "latest report unchanged: reports/local_observer_v01.json",
            "last_observed_at": "2026-05-07T13:51:25.804796+00:00",
            "recommended_action": "keep current handoff_summary",
        },
        handoff={
            "version": "local_observer_v01",
            "handoff_summary": "次は local_observer_v01 PoC を最小スコープで進める。",
        },
        latest_commit={
            "hash": "abc",
            "short_hash": "abc",
            "subject": "Add resume command v01",
            "committed_at": "2026-05-07T14:03:00+00:00",
        },
        latest_fixed_memo={"path": "docs/MINI_DAEMON_V01_FIXED.md"},
    )
    assert summary["current_status"] == "Resident Layer v1 fixed"
    assert summary["stale_handoff"] is True
    assert summary["stale_reason"] == (
        "handoff_summary points to local_observer_v01, but latest commit is resume_command_v01"
    )
    assert summary["next_action"] == "Refresh handoff_summary from latest fixed commits."


def test_resume_command_v02_keeps_fresh_handoff() -> None:
    summary = build_resume_command_from_sources_v02(
        observer={
            "source": "mini_daemon_log",
            "resume_summary": "latest report unchanged",
            "recommended_action": "keep current handoff_summary",
        },
        handoff={
            "version": "local_observer_v01",
            "handoff_summary": "Resident Layer fixed. resume_command_v01 is latest.",
        },
        latest_commit={
            "hash": "abc",
            "short_hash": "abc",
            "subject": "Add resume command v01",
            "committed_at": "2026-05-07T14:03:00+00:00",
        },
    )
    assert summary["stale_handoff"] is False
    assert summary["stale_reason"] is None
    assert summary["next_action"] == "keep current handoff_summary"


def test_pick_resume_token_normalizes_commit_subject() -> None:
    assert pick_resume_token_v02("Add resume command v01") == "resume_command_v01"
    assert pick_resume_token_v02("Add local observer v04") == "local_observer_v04"
