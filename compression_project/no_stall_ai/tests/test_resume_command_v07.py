from __future__ import annotations

from no_stall.observation.resume_command_v07 import (
    build_resume_command_from_sources_v07,
    format_oneline_last_seen_v07,
    limit_refresh_steps_v07,
    normalize_oneline_next_v07,
    render_explain_v07,
    render_human_summary_v07,
    render_oneline_v07,
)


def test_resume_command_v07_adds_human_summary() -> None:
    summary = build_resume_command_from_sources_v07(
        observer={
            "source": "mini_daemon_log",
            "resume_summary": "latest report unchanged",
            "last_observed_at": "2026-05-07T13:51:25Z",
            "recommended_action": "keep current handoff_summary",
        },
        handoff={
            "version": "local_observer_v01",
            "handoff_summary": "次は local_observer_v01 PoC を最小スコープで進める。",
        },
        latest_commit={
            "hash": "abc",
            "short_hash": "abc",
            "subject": "Add resume command v06 refresh checklist",
            "committed_at": "2026-05-08T00:50:00+09:00",
        },
        latest_fixed_memo={"path": "docs/RESUME_COMMAND_V06_FIXED.md"},
    )
    assert summary["version"] == "resume_command_v07"
    assert summary["human_summary"] == {
        "status": "Resident Layer v1.3.1",
        "last_seen": "2026-05-07T13:51:25Z",
        "stale": (
            "true (handoff_summary points to local_observer_v01, "
            "but latest commit is resume_command_v06)"
        ),
        "next": (
            "Rebuild handoff from RESIDENT_LAYER_V1_OVERVIEW.md and latest commits "
            "(see checklist S1-S4)"
        ),
    }


def test_render_human_summary_v07_outputs_four_lines() -> None:
    summary = {
        "human_summary": {
            "status": "Resident Layer v1.3.1",
            "last_seen": "2026-05-07T13:51:25Z",
            "stale": "true (handoff vs latest commit)",
            "next": "Rebuild handoff (see checklist S1-S4)",
        }
    }
    assert render_human_summary_v07(summary) == (
        "Status: Resident Layer v1.3.1\n"
        "Last seen: 2026-05-07T13:51:25Z\n"
        "Stale: true (handoff vs latest commit)\n"
        "Next: Rebuild handoff (see checklist S1-S4)"
    )


def test_render_oneline_v07_outputs_copy_friendly_line() -> None:
    summary = {
        "stale_handoff": True,
        "last_observed_at": "2026-05-07T13:51:25.804796+00:00",
        "next_action": "Refresh handoff_summary from latest fixed commits.",
        "human_summary": {
            "status": "Resident Layer v1.3.1",
            "last_seen": "2026-05-07T13:51:25Z",
            "stale": "true (handoff vs latest commit)",
            "next": "Rebuild handoff (see checklist S1-S2)",
        },
    }
    assert render_oneline_v07(summary) == (
        "Status: v1.4 | Last: 2026-05-07T13:51Z | Stale: yes | Next: rebuild handoff"
    )


def test_render_oneline_v07_marks_non_stale_as_no() -> None:
    assert render_oneline_v07(
        {
            "stale_handoff": False,
            "human_summary": {
                "status": "Resident Layer v1.3.1",
                "last_seen": "unknown",
                "next": "keep current handoff_summary",
            },
            "next_action": "keep current handoff_summary",
        }
    ) == (
        "Status: v1.4 | Last: unknown | Stale: no | Next: keep handoff"
    )


def test_format_oneline_last_seen_v07_shortens_to_minute() -> None:
    assert format_oneline_last_seen_v07("2026-05-07T13:51:25.804796+00:00") == (
        "2026-05-07T13:51Z"
    )


def test_normalize_oneline_next_v07_handles_common_actions() -> None:
    assert normalize_oneline_next_v07({"stale_handoff": True}) == "rebuild handoff"
    assert normalize_oneline_next_v07(
        {"stale_handoff": False, "next_action": "keep current handoff_summary"}
    ) == "keep handoff"
    assert normalize_oneline_next_v07(
        {"stale_handoff": False, "next_action": "Refresh handoff_summary from latest fixed commits."}
    ) == "refresh handoff"


def test_limit_refresh_steps_v07_limits_json_steps_without_mutating_original() -> None:
    summary = {
        "refresh_candidate": {
            "steps": [
                {"id": "S1"},
                {"id": "S2"},
                {"id": "S3"},
            ]
        },
        "human_summary": {"next": "old"},
        "next_action": "Refresh handoff_summary",
    }
    limited = limit_refresh_steps_v07(summary, 2)
    assert limited["refresh_candidate"]["steps"] == [{"id": "S1"}, {"id": "S2"}]
    assert limited["human_summary"]["next"] == "Refresh handoff_summary (see checklist S1-S2)"
    assert summary["refresh_candidate"]["steps"] == [{"id": "S1"}, {"id": "S2"}, {"id": "S3"}]


def test_render_explain_v07_expands_stale_reason_and_evidence() -> None:
    summary = {
        "stale_handoff": True,
        "stale_reason": (
            "handoff_summary points to local_observer_v01, "
            "but latest commit is resume_command_v07"
        ),
        "refresh_candidate": {
            "evidence": "handoff points to local_observer_v01, latest commit is resume_command_v07"
        },
    }
    assert render_explain_v07(summary) == (
        "Why stale:\n"
        "- handoff points to local_observer_v01\n"
        "- latest commit is resume_command_v07\n"
        "- mismatch detected in observer lineage\n"
        "- evidence: handoff points to local_observer_v01, latest commit is resume_command_v07"
    )


def test_render_explain_v07_handles_non_stale_summary() -> None:
    assert render_explain_v07({"stale_handoff": False}) == (
        "Why stale:\n"
        "- no stale handoff detected"
    )
