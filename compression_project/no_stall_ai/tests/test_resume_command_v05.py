from __future__ import annotations

from no_stall.observation.resume_command_v05 import (
    REFRESH_STEPS_V05,
    build_resume_command_from_sources_v05,
)


def test_resume_command_v05_adds_refresh_steps_for_stale_handoff() -> None:
    summary = build_resume_command_from_sources_v05(
        observer={
            "source": "mini_daemon_log",
            "resume_summary": "latest report unchanged",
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
            "subject": "Add resume command v04 refresh evidence",
            "committed_at": "2026-05-08T00:30:00+09:00",
        },
        latest_fixed_memo={"path": "docs/RESUME_COMMAND_V04_FIXED.md"},
    )
    assert summary["version"] == "resume_command_v05"
    assert summary["stale_handoff"] is True
    assert summary["refresh_candidate"]["from"] == [
        "latest_commit",
        "fixed_memo",
        "handoff_report",
        "daemon_log",
    ]
    assert summary["refresh_candidate"]["evidence"] == (
        "handoff points to local_observer_v01, latest commit is resume_command_v04"
    )
    assert summary["refresh_candidate"]["steps"] == REFRESH_STEPS_V05


def test_resume_command_v05_omits_refresh_steps_when_handoff_is_fresh() -> None:
    summary = build_resume_command_from_sources_v05(
        observer={"source": "mini_daemon_log", "resume_summary": "latest report unchanged"},
        handoff={
            "version": "local_observer_v01",
            "handoff_summary": "resume_command_v04 is current.",
        },
        latest_commit={
            "hash": "abc",
            "short_hash": "abc",
            "subject": "Add resume command v04 refresh evidence",
            "committed_at": "2026-05-08T00:30:00+09:00",
        },
    )
    assert summary["stale_handoff"] is False
    assert summary["refresh_candidate"] is None
