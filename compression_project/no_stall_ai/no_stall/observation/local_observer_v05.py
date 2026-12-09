from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from no_stall.observation.local_observer_v04 import build_local_observer_v04
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL


DEFAULT_HANDOFF_REPORT = Path("reports/local_observer_v01.json")
DEFAULT_ENTRY_LIMIT_V05 = 3
RECENT_LOG_SECONDS_V05 = 24 * 60 * 60


def build_local_observer_v05(
    *,
    root_path: Path | None = None,
    daemon_log_path: Path = DEFAULT_LOG_JSONL,
    handoff_report_path: Path = DEFAULT_HANDOFF_REPORT,
    entry_limit: int = DEFAULT_ENTRY_LIMIT_V05,
    latest_commit_subject: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    root = root_path or Path.cwd()
    base = build_local_observer_v04(
        daemon_log_path=_resolve(root, daemon_log_path),
        entry_limit=max(1, int(entry_limit)),
    )
    handoff_summary = read_handoff_summary_v05(_resolve(root, handoff_report_path))
    commit_subject = latest_commit_subject
    if commit_subject is None:
        commit_subject = read_latest_git_commit_subject_v05(root)
    confidence = assess_observer_confidence_v05(
        base,
        handoff_summary=handoff_summary,
        latest_commit_subject=commit_subject,
        now=now,
    )
    return {
        **base,
        "version": "local_observer_v05",
        "handoff_summary_observed": handoff_summary,
        "latest_commit_subject": commit_subject,
        **confidence,
    }


def assess_observer_confidence_v05(
    summary: dict[str, Any],
    *,
    handoff_summary: str | None,
    latest_commit_subject: str | None,
    now: datetime | None = None,
) -> dict[str, Any]:
    entries_used = int(summary.get("entries_used") or 0)
    age_seconds = compute_log_age_seconds_v05(summary.get("last_observed_at"), now=now)
    recent_log = age_seconds is not None and age_seconds <= RECENT_LOG_SECONDS_V05
    commit_drift = detect_commit_drift_v05(
        handoff_summary=handoff_summary,
        latest_commit_subject=latest_commit_subject,
    )

    if entries_used >= 3 and recent_log and commit_drift is False:
        confidence = "high"
    elif entries_used >= 1 and (recent_log or commit_drift is False):
        confidence = "med"
    else:
        confidence = "low"

    return {
        "confidence": confidence,
        "confidence_reason": build_confidence_reason_v05(
            entries_used=entries_used,
            recent_log=recent_log,
            age_seconds=age_seconds,
            commit_drift=commit_drift,
        ),
        "confidence_inputs": {
            "entries_used": entries_used,
            "log_age_seconds": age_seconds,
            "recent_log": recent_log,
            "commit_drift": commit_drift,
        },
    }


def build_confidence_reason_v05(
    *,
    entries_used: int,
    recent_log: bool,
    age_seconds: int | None,
    commit_drift: bool | None,
) -> str:
    parts = [
        f"entries_used={entries_used}",
        "recent daemon log" if recent_log else _stale_log_reason(age_seconds),
    ]
    if commit_drift is False:
        parts.append("no commit drift")
    elif commit_drift is True:
        parts.append("commit drift detected")
    else:
        parts.append("commit drift unknown")
    return ", ".join(parts)


def compute_log_age_seconds_v05(value: Any, *, now: datetime | None = None) -> int | None:
    if not value:
        return None
    observed = parse_timestamp_v05(str(value))
    if observed is None:
        return None
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return max(0, int((current.astimezone(timezone.utc) - observed).total_seconds()))


def detect_commit_drift_v05(
    *,
    handoff_summary: str | None,
    latest_commit_subject: str | None,
) -> bool | None:
    latest_token = extract_lineage_token_v05(latest_commit_subject)
    if latest_token is None:
        return None
    handoff_token = extract_lineage_token_v05(handoff_summary)
    if handoff_token is None:
        return True
    return handoff_token != latest_token


def extract_lineage_token_v05(text: str | None) -> str | None:
    if not text:
        return None
    normalized = str(text).lower().replace(" ", "_")
    prefixes = ["resume_command", "local_observer", "mini_daemon"]
    for prefix in prefixes:
        marker = f"{prefix}_v"
        index = normalized.find(marker)
        if index < 0:
            continue
        end = index + len(marker)
        while end < len(normalized) and normalized[end].isdigit():
            end += 1
        return normalized[index:end]
    return None


def parse_timestamp_v05(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def read_handoff_summary_v05(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    if not isinstance(data, dict):
        return None
    value = data.get("handoff_summary")
    return str(value) if value else None


def read_latest_git_commit_subject_v05(root: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%s"],
            cwd=root,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    subject = result.stdout.strip()
    return subject or None


def render_local_observer_markdown_v05(summary: dict[str, Any]) -> str:
    lines = [
        "# local_observer_v05",
        "",
        f"- source: {summary.get('source')}",
        f"- resume_summary: {summary.get('resume_summary')}",
        f"- last_observed_at: {summary.get('last_observed_at')}",
        f"- entries_used: {summary.get('entries_used')}",
        f"- confidence: {summary.get('confidence')}",
        f"- confidence_reason: {summary.get('confidence_reason')}",
        f"- recommended_action: {summary.get('recommended_action')}",
        "",
    ]
    return "\n".join(lines)


def write_local_observer_outputs_v05(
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
        out_md.write_text(render_local_observer_markdown_v05(summary), encoding="utf-8")


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path


def _stale_log_reason(age_seconds: int | None) -> str:
    if age_seconds is None:
        return "daemon log age unknown"
    return f"stale daemon log age_seconds={age_seconds}"
