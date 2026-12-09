from __future__ import annotations

from no_stall.observation.resume_command_v03 import build_resume_command_from_sources_v03


def test_resume_command_v03_adds_refresh_candidate_for_stale_handoff() -> None:
    summary = build_resume_command_from_sources_v03(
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
            "subject": "Add resume command v02 stale handoff detection",
            "committed_at": "2026-05-08T00:10:00+09:00",
        },
        latest_fixed_memo={"path": "docs/MINI_DAEMON_V01_FIXED.md"},
    )
    assert summary["version"] == "resume_command_v03"
    assert summary["stale_handoff"] is True
    assert summary["refresh_candidate"] == {
        "current_status": "Resident Layer v1 fixed",
        "next_action": "Continue with resume_command_v02 validation or refresh handoff_summary.",
        "source": {
            "latest_commit": summary["latest_commit"],
            "latest_fixed_memo": summary["latest_fixed_memo"],
            "last_observed_at": "2026-05-07T13:51:25.804796+00:00",
        },
    }


def test_resume_command_v03_omits_refresh_candidate_when_handoff_is_fresh() -> None:
    summary = build_resume_command_from_sources_v03(
        observer={"source": "mini_daemon_log", "resume_summary": "latest report unchanged"},
        handoff={
            "version": "local_observer_v01",
            "handoff_summary": "resume_command_v02 is current.",
        },
        latest_commit={
            "hash": "abc",
            "short_hash": "abc",
            "subject": "Add resume command v02 stale handoff detection",
            "committed_at": "2026-05-08T00:10:00+09:00",
        },
    )
    assert summary["stale_handoff"] is False
    assert summary["refresh_candidate"] is None
