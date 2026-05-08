from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from no_stall.observation.local_observer_v04 import (
    DEFAULT_ENTRY_LIMIT,
    build_local_observer_v04,
)
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL


DEFAULT_HANDOFF_REPORT = Path("reports/local_observer_v01.json")
DEFAULT_FIXED_MEMO_DIR = Path("docs")


def build_resume_command_v02(
    *,
    root_path: Path | None = None,
    handoff_report_path: Path = DEFAULT_HANDOFF_REPORT,
    daemon_log_path: Path = DEFAULT_LOG_JSONL,
    fixed_memo_dir: Path = DEFAULT_FIXED_MEMO_DIR,
    entry_limit: int = DEFAULT_ENTRY_LIMIT,
) -> dict[str, Any]:
    root = root_path or Path.cwd()
    report_path = _resolve(root, handoff_report_path)
    memo_dir = _resolve(root, fixed_memo_dir)
    observer = build_local_observer_v04(
        daemon_log_path=_resolve(root, daemon_log_path),
        entry_limit=entry_limit,
    )
    handoff = read_json_dict_v02(report_path)
    latest_commit = read_latest_git_commit_v02(root)
    latest_fixed_memo = read_latest_fixed_memo_v02(memo_dir)
    return build_resume_command_from_sources_v02(
        observer=observer,
        handoff=handoff,
        latest_commit=latest_commit,
        latest_fixed_memo=latest_fixed_memo,
    )


def build_resume_command_from_sources_v02(
    *,
    observer: dict[str, Any],
    handoff: dict[str, Any],
    latest_commit: dict[str, Any] | None,
    latest_fixed_memo: dict[str, Any] | None = None,
) -> dict[str, Any]:
    handoff_summary = str(handoff.get("handoff_summary") or "")
    latest_subject = str((latest_commit or {}).get("subject") or "")
    latest_token = pick_resume_token_v02(latest_subject)
    handoff_has_latest = bool(latest_token and latest_token in handoff_summary)
    stale_handoff = bool(latest_token and not handoff_has_latest)
    stale_reason = None
    if stale_handoff:
        stale_reason = (
            f"handoff_summary points to {_describe_handoff_target(handoff_summary)}, "
            f"but latest commit is {latest_token}"
        )

    if stale_handoff:
        next_action = "Refresh handoff_summary from latest fixed commits."
    else:
        next_action = str(observer.get("recommended_action") or "Continue from latest handoff summary.")

    return {
        "version": "resume_command_v02",
        "current_status": infer_current_status_v02(
            observer=observer,
            latest_commit=latest_commit,
            latest_fixed_memo=latest_fixed_memo,
        ),
        "stale_handoff": stale_handoff,
        "stale_reason": stale_reason,
        "next_action": next_action,
        "latest_commit": latest_commit,
        "latest_fixed_memo": latest_fixed_memo,
        "last_observed_at": observer.get("last_observed_at"),
        "source": {
            "observer": observer.get("source"),
            "handoff_report": handoff.get("version"),
        },
        "resume_summary": observer.get("resume_summary"),
        "handoff_summary": handoff_summary,
    }


def infer_current_status_v02(
    *,
    observer: dict[str, Any],
    latest_commit: dict[str, Any] | None,
    latest_fixed_memo: dict[str, Any] | None,
) -> str:
    subject = str((latest_commit or {}).get("subject") or "")
    memo_name = str((latest_fixed_memo or {}).get("path") or "")
    if "resume_command_v01" in subject or "MINI_DAEMON_V01_FIXED" in memo_name:
        return "Resident Layer v1 fixed"
    restored = str(observer.get("resume_summary") or "")
    if restored:
        return "Resident Layer available"
    return "Resident Layer status unknown"


def pick_resume_token_v02(text: str) -> str | None:
    known_tokens = [
        "resume_command_v07",
        "resume_command_v06",
        "resume_command_v05",
        "resume_command_v04",
        "resume_command_v03",
        "resume_command_v02",
        "resume_command_v01",
        "local_observer_v05",
        "local_observer_v04",
        "local_observer_v03",
        "local_observer_v02",
        "local_observer_v01",
        "mini_daemon_v02",
        "mini_daemon_v01",
    ]
    for token in known_tokens:
        if token in text:
            return token
    normalized = text.lower().replace(" ", "_")
    for token in known_tokens:
        if token in normalized:
            return token
    return None


def read_json_dict_v02(path: Path) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def read_latest_git_commit_v02(root: Path) -> dict[str, Any] | None:
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%H%x00%h%x00%s%x00%cI"],
            cwd=root,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    parts = result.stdout.rstrip("\n").split("\x00")
    if len(parts) != 4:
        return None
    return {
        "hash": parts[0],
        "short_hash": parts[1],
        "subject": parts[2],
        "committed_at": parts[3],
    }


def read_latest_fixed_memo_v02(path: Path) -> dict[str, Any] | None:
    if not path.exists() or not path.is_dir():
        return None
    memos = sorted(
        path.glob("*FIXED*.md"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    if not memos:
        return None
    latest = memos[0]
    return {
        "path": latest.as_posix(),
        "updated_at_epoch": latest.stat().st_mtime,
    }


def _describe_handoff_target(handoff_summary: str) -> str:
    token = pick_resume_token_v02(handoff_summary)
    return token or "an older handoff target"


def _resolve(root: Path, path: Path) -> Path:
    if path.is_absolute():
        return path
    return root / path
