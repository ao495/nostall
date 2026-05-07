from __future__ import annotations

from pathlib import Path
from typing import Any

from no_stall.observation.local_observer_v04 import (
    DEFAULT_ENTRY_LIMIT,
    build_local_observer_v04,
)
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL


def build_resume_command_v01(
    *,
    daemon_log_path: Path = DEFAULT_LOG_JSONL,
    entry_limit: int = DEFAULT_ENTRY_LIMIT,
) -> dict[str, Any]:
    restored = build_local_observer_v04(
        daemon_log_path=daemon_log_path,
        entry_limit=entry_limit,
    )
    return build_resume_command_from_observer_v01(restored)


def build_resume_command_from_observer_v01(restored: dict[str, Any]) -> dict[str, Any]:
    entries_used = int(restored.get("entries_used") or 0)
    recommended_action = str(restored.get("recommended_action") or "")
    if entries_used <= 0:
        current_status = "Resident Layer available. No daemon observation log found."
        next_action = "Run mini_daemon_v02 once."
    elif recommended_action == "refresh handoff_summary":
        current_status = "Resident Layer available. Latest daemon observation restored."
        next_action = "Refresh handoff_summary."
    else:
        current_status = "Resident Layer available. Latest daemon observation restored."
        next_action = "Continue from latest handoff summary."

    return {
        "version": "resume_command_v01",
        "current_status": current_status,
        "last_observed_at": restored.get("last_observed_at"),
        "next_action": next_action,
        "source": restored.get("source"),
        "resume_summary": restored.get("resume_summary"),
    }
