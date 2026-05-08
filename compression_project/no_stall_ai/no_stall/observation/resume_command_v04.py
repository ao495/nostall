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
    pick_resume_token_v02,
)


REFRESH_SOURCES_V04 = ["latest_commit", "fixed_memo", "handoff_report", "daemon_log"]
PROPOSED_NEXT_ACTION_V04 = (
    "Rebuild handoff from RESIDENT_LAYER_V1_OVERVIEW.md and latest commits"
)


def build_resume_command_v04(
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
    return add_refresh_evidence_v04(summary)


def build_resume_command_from_sources_v04(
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
    return add_refresh_evidence_v04(summary)


def add_refresh_evidence_v04(summary: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(summary)
    enriched["version"] = "resume_command_v04"
    if bool(enriched.get("stale_handoff")):
        enriched["refresh_candidate"] = build_refresh_candidate_v04(enriched)
    else:
        enriched["refresh_candidate"] = None
    return enriched


def build_refresh_candidate_v04(summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "from": list(REFRESH_SOURCES_V04),
        "evidence": build_refresh_evidence_line_v04(summary),
        "proposed_next_action": PROPOSED_NEXT_ACTION_V04,
        "source": {
            "latest_commit": summary.get("latest_commit"),
            "latest_fixed_memo": summary.get("latest_fixed_memo"),
            "handoff_report": (summary.get("source") or {}).get("handoff_report"),
            "daemon_log": (summary.get("source") or {}).get("observer"),
        },
    }


def build_refresh_evidence_line_v04(summary: dict[str, Any]) -> str:
    handoff_target = pick_resume_token_v02(str(summary.get("handoff_summary") or ""))
    latest_commit = summary.get("latest_commit") or {}
    latest_target = pick_resume_token_v02(str(latest_commit.get("subject") or ""))
    return (
        f"handoff points to {handoff_target or 'an older handoff target'}, "
        f"latest commit is {latest_target or 'unknown'}"
    )
