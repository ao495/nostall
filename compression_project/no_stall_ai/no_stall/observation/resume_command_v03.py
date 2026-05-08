from __future__ import annotations

from pathlib import Path
from typing import Any

from no_stall.observation.local_observer_v04 import DEFAULT_ENTRY_LIMIT
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL
from no_stall.observation.resume_command_v02 import (
    DEFAULT_FIXED_MEMO_DIR,
    DEFAULT_HANDOFF_REPORT,
    build_resume_command_from_sources_v02,
    build_resume_command_v02,
)


def build_resume_command_v03(
    *,
    root_path: Path | None = None,
    handoff_report_path: Path = DEFAULT_HANDOFF_REPORT,
    daemon_log_path: Path = DEFAULT_LOG_JSONL,
    fixed_memo_dir: Path = DEFAULT_FIXED_MEMO_DIR,
    entry_limit: int = DEFAULT_ENTRY_LIMIT,
) -> dict[str, Any]:
    summary = build_resume_command_v02(
        root_path=root_path,
        handoff_report_path=handoff_report_path,
        daemon_log_path=daemon_log_path,
        fixed_memo_dir=fixed_memo_dir,
        entry_limit=entry_limit,
    )
    return add_refresh_candidate_v03(summary)


def build_resume_command_from_sources_v03(
    *,
    observer: dict[str, Any],
    handoff: dict[str, Any],
    latest_commit: dict[str, Any] | None,
    latest_fixed_memo: dict[str, Any] | None = None,
) -> dict[str, Any]:
    summary = build_resume_command_from_sources_v02(
        observer=observer,
        handoff=handoff,
        latest_commit=latest_commit,
        latest_fixed_memo=latest_fixed_memo,
    )
    return add_refresh_candidate_v03(summary)


def add_refresh_candidate_v03(summary: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(summary)
    enriched["version"] = "resume_command_v03"
    if bool(enriched.get("stale_handoff")):
        enriched["refresh_candidate"] = build_refresh_candidate_v03(enriched)
    else:
        enriched["refresh_candidate"] = None
    return enriched


def build_refresh_candidate_v03(summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "current_status": summary.get("current_status") or "Resident Layer available",
        "next_action": "Continue with resume_command_v02 validation or refresh handoff_summary.",
        "source": {
            "latest_commit": summary.get("latest_commit"),
            "latest_fixed_memo": summary.get("latest_fixed_memo"),
            "last_observed_at": summary.get("last_observed_at"),
        },
    }
