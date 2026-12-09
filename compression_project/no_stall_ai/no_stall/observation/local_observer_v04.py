from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL


DEFAULT_ENTRY_LIMIT = 1


def build_local_observer_v04(
    *,
    daemon_log_path: Path = DEFAULT_LOG_JSONL,
    entry_limit: int = DEFAULT_ENTRY_LIMIT,
) -> dict[str, Any]:
    entries = read_mini_daemon_log_entries_v04(
        daemon_log_path,
        limit=max(1, int(entry_limit)),
    )
    latest = entries[-1] if entries else None
    return build_resume_from_daemon_entries_v04(entries=entries, latest=latest)


def read_mini_daemon_log_entries_v04(path: Path, *, limit: int = DEFAULT_ENTRY_LIMIT) -> list[dict[str, Any]]:
    if not path.exists() or not path.is_file():
        return []

    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fp:
        for line in fp:
            raw = line.strip()
            if not raw:
                continue
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                rows.append(data)
    return rows[-max(1, int(limit)):]


def build_resume_from_daemon_entries_v04(
    *,
    entries: list[dict[str, Any]],
    latest: dict[str, Any] | None,
) -> dict[str, Any]:
    if latest is None:
        return {
            "version": "local_observer_v04",
            "source": "mini_daemon_log",
            "resume_summary": "no mini daemon observation log available",
            "last_observed_at": None,
            "entries_used": 0,
            "latest_report": None,
            "change_detected": False,
            "recommended_action": "run mini_daemon_v02 once",
        }

    change_summary = str(latest.get("change_summary") or "no change summary")
    recommended_action = str(latest.get("recommended_action") or "keep current handoff_summary")
    return {
        "version": "local_observer_v04",
        "source": "mini_daemon_log",
        "resume_summary": _build_resume_summary(
            change_summary=change_summary,
            recommended_action=recommended_action,
        ),
        "last_observed_at": latest.get("timestamp"),
        "entries_used": len(entries),
        "latest_report": latest.get("latest_report"),
        "change_detected": bool(latest.get("change_detected")),
        "recommended_action": recommended_action,
        "entries": entries,
    }


def render_local_observer_markdown_v04(summary: dict[str, Any]) -> str:
    lines = [
        "# local_observer_v04",
        "",
        f"- source: {summary.get('source')}",
        f"- resume_summary: {summary.get('resume_summary')}",
        f"- last_observed_at: {summary.get('last_observed_at')}",
        f"- entries_used: {summary.get('entries_used')}",
        f"- latest_report: {summary.get('latest_report') or 'none'}",
        f"- change_detected: {str(bool(summary.get('change_detected'))).lower()}",
        f"- recommended_action: {summary.get('recommended_action')}",
        "",
    ]
    return "\n".join(lines)


def write_local_observer_outputs_v04(
    summary: dict[str, Any],
    *,
    out_json: Path | None = None,
    out_md: Path | None = None,
) -> None:
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if out_md:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_local_observer_markdown_v04(summary), encoding="utf-8")


def _build_resume_summary(*, change_summary: str, recommended_action: str) -> str:
    return f"{change_summary}. {recommended_action}."
