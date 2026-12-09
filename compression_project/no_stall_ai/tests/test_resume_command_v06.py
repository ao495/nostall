from __future__ import annotations

from no_stall.observation.resume_command_v06 import (
    REFRESH_CHECKLIST_STEPS_V06,
    build_resume_command_from_sources_v06,
)


def test_resume_command_v06_adds_refresh_checklist_for_stale_handoff() -> None:
    summary = build_resume_command_from_sources_v06(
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
            "subject": "Add resume command v05 refresh steps",
            "committed_at": "2026-05-08T00:40:00+09:00",
        },
        latest_fixed_memo={"path": "docs/RESUME_COMMAND_V05_FIXED.md"},
    )
    assert summary["version"] == "resume_command_v06"
    assert summary["stale_handoff"] is True
    assert summary["refresh_candidate"]["steps"] == REFRESH_CHECKLIST_STEPS_V06
    assert summary["refresh_candidate"]["steps"][0] == {
        "id": "S1",
        "action": "Open RESIDENT_LAYER_V1_OVERVIEW.md",
        "expected_output": "Overview loaded",
        "verify": "file_exists && section_present",
    }


def test_resume_command_v06_omits_refresh_checklist_when_handoff_is_fresh() -> None:
    summary = build_resume_command_from_sources_v06(
        observer={"source": "mini_daemon_log", "resume_summary": "latest report unchanged"},
        handoff={
            "version": "local_observer_v01",
            "handoff_summary": "resume_command_v05 is current.",
        },
        latest_commit={
            "hash": "abc",
            "short_hash": "abc",
            "subject": "Add resume command v05 refresh steps",
            "committed_at": "2026-05-08T00:40:00+09:00",
        },
    )
    assert summary["stale_handoff"] is False
    assert summary["refresh_candidate"] is None
