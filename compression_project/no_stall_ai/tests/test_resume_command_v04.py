from __future__ import annotations

from no_stall.observation.resume_command_v04 import build_resume_command_from_sources_v04


def test_resume_command_v04_adds_refresh_evidence_for_stale_handoff() -> None:
    summary = build_resume_command_from_sources_v04(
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
            "subject": "Add resume command v03 refresh candidate",
            "committed_at": "2026-05-08T00:20:00+09:00",
        },
        latest_fixed_memo={"path": "docs/RESUME_COMMAND_V01_V03_FIXED.md"},
    )
    assert summary["version"] == "resume_command_v04"
    assert summary["stale_handoff"] is True
    assert summary["refresh_candidate"] == {
        "from": ["latest_commit", "fixed_memo", "handoff_report", "daemon_log"],
        "evidence": "handoff points to local_observer_v01, latest commit is resume_command_v03",
        "proposed_next_action": (
            "Rebuild handoff from RESIDENT_LAYER_V1_OVERVIEW.md and latest commits"
        ),
        "source": {
            "latest_commit": summary["latest_commit"],
            "latest_fixed_memo": summary["latest_fixed_memo"],
            "handoff_report": "local_observer_v01",
            "daemon_log": "mini_daemon_log",
        },
    }


def test_resume_command_v04_omits_refresh_candidate_when_handoff_is_fresh() -> None:
    summary = build_resume_command_from_sources_v04(
        observer={"source": "mini_daemon_log", "resume_summary": "latest report unchanged"},
        handoff={
            "version": "local_observer_v01",
            "handoff_summary": "resume_command_v03 is current.",
        },
        latest_commit={
            "hash": "abc",
            "short_hash": "abc",
            "subject": "Add resume command v03 refresh candidate",
            "committed_at": "2026-05-08T00:20:00+09:00",
        },
    )
    assert summary["stale_handoff"] is False
    assert summary["refresh_candidate"] is None
