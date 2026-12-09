from __future__ import annotations

from pathlib import Path
from typing import Any

from no_stall.observation.local_observer_v04 import DEFAULT_ENTRY_LIMIT
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL
from no_stall.observation.resume_command_v02 import DEFAULT_FIXED_MEMO_DIR, DEFAULT_HANDOFF_REPORT
from no_stall.observation.resume_command_v05 import (
    build_resume_command_from_sources_v05,
    build_resume_command_v05,
)


REFRESH_CHECKLIST_STEPS_V06 = [
    {
        "id": "S1",
        "action": "Open RESIDENT_LAYER_V1_OVERVIEW.md",
        "expected_output": "Overview loaded",
        "verify": "file_exists && section_present",
    },
    {
        "id": "S2",
        "action": "Identify latest fixed components",
        "expected_output": "v01-v05 listed",
        "verify": "match_count >= 5",
    },
    {
        "id": "S3",
        "action": "Rebuild handoff_summary from latest commits",
        "expected_output": "handoff_summary matches latest resume command",
        "verify": "latest_commit_token in handoff_summary",
    },
    {
        "id": "S4",
        "action": "Verify against mini_daemon_log",
        "expected_output": "daemon log source and last_observed_at confirmed",
        "verify": "daemon_log_available && last_observed_at_present",
    },
]


def build_resume_command_v06(
    *,
    root_path: Path | None = None,
    handoff_report_path: Path = DEFAULT_HANDOFF_REPORT,
    daemon_log_path: Path = DEFAULT_LOG_JSONL,
    fixed_memo_dir: Path = DEFAULT_FIXED_MEMO_DIR,
    entry_limit: int = DEFAULT_ENTRY_LIMIT,
) -> dict[str, Any]:
    summary = build_resume_command_v05(
        root_path=root_path,
        handoff_report_path=handoff_report_path,
        daemon_log_path=daemon_log_path,
        fixed_memo_dir=fixed_memo_dir,
        entry_limit=entry_limit,
    )
    return add_refresh_checklist_v06(summary)


def build_resume_command_from_sources_v06(
    *,
    observer: dict[str, Any],
    handoff: dict[str, Any],
    latest_commit: dict[str, Any] | None,
    latest_fixed_memo: dict[str, Any] | None = None,
) -> dict[str, Any]:
    summary = build_resume_command_from_sources_v05(
        observer=observer,
        handoff=handoff,
        latest_commit=latest_commit,
        latest_fixed_memo=latest_fixed_memo,
    )
    return add_refresh_checklist_v06(summary)


def add_refresh_checklist_v06(summary: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(summary)
    enriched["version"] = "resume_command_v06"
    candidate = enriched.get("refresh_candidate")
    if isinstance(candidate, dict):
        enriched["refresh_candidate"] = {
            **candidate,
            "steps": [dict(step) for step in REFRESH_CHECKLIST_STEPS_V06],
        }
    else:
        enriched["refresh_candidate"] = None
    return enriched
