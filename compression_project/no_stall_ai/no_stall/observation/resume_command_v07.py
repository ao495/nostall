from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

from no_stall.observation.local_observer_v04 import DEFAULT_ENTRY_LIMIT
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL
from no_stall.observation.resume_command_v02 import DEFAULT_FIXED_MEMO_DIR, DEFAULT_HANDOFF_REPORT
from no_stall.observation.resume_command_v06 import (
    build_resume_command_from_sources_v06,
    build_resume_command_v06,
)


RESIDENT_LAYER_VERSION_V07 = "Resident Layer v1.3.1"


def build_resume_command_v07(
    *,
    root_path: Path | None = None,
    handoff_report_path: Path = DEFAULT_HANDOFF_REPORT,
    daemon_log_path: Path = DEFAULT_LOG_JSONL,
    fixed_memo_dir: Path = DEFAULT_FIXED_MEMO_DIR,
    entry_limit: int = DEFAULT_ENTRY_LIMIT,
) -> dict[str, Any]:
    summary = build_resume_command_v06(
        root_path=root_path,
        handoff_report_path=handoff_report_path,
        daemon_log_path=daemon_log_path,
        fixed_memo_dir=fixed_memo_dir,
        entry_limit=entry_limit,
    )
    return add_human_summary_v07(summary)


def build_resume_command_from_sources_v07(
    *,
    observer: dict[str, Any],
    handoff: dict[str, Any],
    latest_commit: dict[str, Any] | None,
    latest_fixed_memo: dict[str, Any] | None = None,
) -> dict[str, Any]:
    summary = build_resume_command_from_sources_v06(
        observer=observer,
        handoff=handoff,
        latest_commit=latest_commit,
        latest_fixed_memo=latest_fixed_memo,
    )
    return add_human_summary_v07(summary)


def add_human_summary_v07(summary: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(summary)
    enriched["version"] = "resume_command_v07"
    enriched["human_summary"] = build_human_summary_v07(enriched)
    return enriched


def build_human_summary_v07(summary: dict[str, Any]) -> dict[str, str]:
    stale = bool(summary.get("stale_handoff"))
    candidate = summary.get("refresh_candidate") if isinstance(summary.get("refresh_candidate"), dict) else {}
    steps = candidate.get("steps") if isinstance(candidate, dict) else None
    step_hint = build_step_hint_v07(steps if isinstance(steps, list) else [])
    next_action = str(candidate.get("proposed_next_action") or summary.get("next_action") or "")
    return {
        "status": RESIDENT_LAYER_VERSION_V07,
        "last_seen": str(summary.get("last_observed_at") or "unknown"),
        "stale": f"{str(stale).lower()} ({summary.get('stale_reason') or 'no stale handoff'})",
        "next": f"{next_action}{step_hint}",
    }


def render_human_summary_v07(summary: dict[str, Any]) -> str:
    human = summary.get("human_summary")
    if not isinstance(human, dict):
        human = build_human_summary_v07(summary)
    return "\n".join(
        [
            f"Status: {human.get('status')}",
            f"Last seen: {human.get('last_seen')}",
            f"Stale: {human.get('stale')}",
            f"Next: {human.get('next')}",
        ]
    )


def render_oneline_v07(summary: dict[str, Any]) -> str:
    stale_label = "yes" if bool(summary.get("stale_handoff")) else "no"
    return (
        "Status: v1.4 | "
        f"Last: {format_oneline_last_seen_v07(summary.get('last_observed_at'))} | "
        f"Stale: {stale_label} | "
        f"Next: {normalize_oneline_next_v07(summary)}"
    )


def render_explain_v07(summary: dict[str, Any]) -> str:
    candidate = summary.get("refresh_candidate")
    evidence = None
    if isinstance(candidate, dict):
        evidence = candidate.get("evidence")
    lines = ["Why stale:"]
    lines.extend(split_stale_reason_v07(str(summary.get("stale_reason") or "")))
    if evidence:
        lines.append(f"- evidence: {evidence}")
    if not bool(summary.get("stale_handoff")):
        lines.append("- no stale handoff detected")
    return "\n".join(lines)


def limit_refresh_steps_v07(summary: dict[str, Any], max_steps: int | None) -> dict[str, Any]:
    if max_steps is None:
        return summary
    limited = deepcopy(summary)
    candidate = limited.get("refresh_candidate")
    if isinstance(candidate, dict) and isinstance(candidate.get("steps"), list):
        candidate["steps"] = candidate["steps"][: max(0, int(max_steps))]
        limited["human_summary"] = build_human_summary_v07(limited)
    return limited


def build_step_hint_v07(steps: list[Any]) -> str:
    ids = [str(step.get("id")) for step in steps if isinstance(step, dict) and step.get("id")]
    if not ids:
        return ""
    if len(ids) == 1:
        return f" (see checklist {ids[0]})"
    return f" (see checklist {ids[0]}-{ids[-1]})"


def split_stale_reason_v07(reason: str) -> list[str]:
    if not reason:
        return []
    if ", but latest commit is " in reason and reason.startswith("handoff_summary points to "):
        left, latest = reason.split(", but latest commit is ", 1)
        handoff = left.removeprefix("handoff_summary points to ")
        return [
            f"- handoff points to {handoff}",
            f"- latest commit is {latest}",
            "- mismatch detected in observer lineage",
        ]
    return [f"- {reason}"]


def format_oneline_last_seen_v07(value: Any) -> str:
    if not value:
        return "unknown"
    text = str(value)
    normalized = text.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return text[:16] + "Z" if len(text) >= 16 else text
    return parsed.strftime("%Y-%m-%dT%H:%MZ")


def normalize_oneline_next_v07(summary: dict[str, Any]) -> str:
    if bool(summary.get("stale_handoff")):
        return "rebuild handoff"
    next_action = str(summary.get("next_action") or "")
    if "keep current handoff_summary" in next_action:
        return "keep handoff"
    if "Refresh handoff_summary" in next_action:
        return "refresh handoff"
    return next_action or "unknown"
