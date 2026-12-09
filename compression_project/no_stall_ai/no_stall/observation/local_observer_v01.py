from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_PHASE_DOC = Path("docs/PHASE10_3_CLASSIFY_FAILURE_DATASET_V01.md")
DEFAULT_OUT_JSON = Path("reports/local_observer_v01.json")
DEFAULT_OUT_MD = Path("reports/local_observer_v01.md")


def build_local_observer_v01(
    *,
    phase_doc_text: str,
    git_status_lines: list[str] | None = None,
    state: dict[str, Any] | None = None,
    latest_log: dict[str, Any] | None = None,
) -> dict[str, Any]:
    phase_status = _extract_phase10_3_status(phase_doc_text)
    git_summary = _summarize_git_status(git_status_lines or [])

    phase_fixed = (
        phase_status.get("control_observation") == "fixed"
        and phase_status.get("diagnostic_confirmation") == "fixed"
    )

    if phase_fixed:
        current_status = "Phase 10.3 完全固定済み"
        blocking_issue = "none"
        next_action = "local_observer_v01 PoC を最小スコープで進める"
    else:
        current_status = "Phase 10.3 未固定"
        blocking_issue = "Phase 10.3 の固定状態を再確認する"
        next_action = "Phase 10.3 の control_observation と diagnostic_confirmation を確認する"

    if state and state.get("blocking_issue"):
        blocking_issue = str(state["blocking_issue"])
    elif latest_log and latest_log.get("blocking_issue"):
        blocking_issue = str(latest_log["blocking_issue"])

    return {
        "version": "local_observer_v01",
        "current_status": current_status,
        "blocking_issue": blocking_issue,
        "next_action": next_action,
        "handoff_summary": _build_handoff_summary(
            current_status=current_status,
            blocking_issue=blocking_issue,
            next_action=next_action,
        ),
        "inputs": {
            "phase10_3_status": phase_status,
            "state_available": bool(state),
            "latest_log_available": bool(latest_log),
            "git_status": git_summary,
        },
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def build_from_paths_v01(
    *,
    phase_doc_path: Path = DEFAULT_PHASE_DOC,
    state_path: Path | None = None,
    latest_log_path: Path | None = None,
    git_status_lines: list[str] | None = None,
) -> dict[str, Any]:
    phase_doc_text = _read_text_or_empty(phase_doc_path)
    state = _read_json_or_none(state_path) if state_path else None
    latest_log = _read_latest_jsonl_or_none(latest_log_path) if latest_log_path else None
    if git_status_lines is None:
        git_status_lines = collect_git_status_lines_v01()
    return build_local_observer_v01(
        phase_doc_text=phase_doc_text,
        git_status_lines=git_status_lines,
        state=state,
        latest_log=latest_log,
    )


def collect_git_status_lines_v01(timeout_seconds: int = 5) -> list[str]:
    try:
        proc = subprocess.run(
            ["git", "status", "--short", "--untracked-files=no"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
    except Exception as exc:
        return [f"git_status_error: {type(exc).__name__}: {exc}"]
    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if proc.stderr.strip():
        lines.append(f"git_status_stderr: {proc.stderr.strip()}")
    return lines


def write_local_observer_outputs_v01(
    summary: dict[str, Any],
    *,
    out_json: Path = DEFAULT_OUT_JSON,
    out_md: Path = DEFAULT_OUT_MD,
) -> None:
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if str(out_md).strip():
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(render_local_observer_markdown_v01(summary), encoding="utf-8")


def render_local_observer_markdown_v01(summary: dict[str, Any]) -> str:
    lines = [
        "# local_observer_v01",
        "",
        f"- current_status: {summary.get('current_status')}",
        f"- blocking_issue: {summary.get('blocking_issue')}",
        f"- next_action: {summary.get('next_action')}",
        "",
        "## Handoff Summary",
        "",
        str(summary.get("handoff_summary") or ""),
        "",
    ]
    return "\n".join(lines)


def _extract_phase10_3_status(text: str) -> dict[str, str | None]:
    status = {
        "control_observation": _extract_status_value(text, "control_observation"),
        "diagnostic_confirmation": _extract_status_value(text, "diagnostic_confirmation"),
        "reproducibility": _extract_status_value(text, "reproducibility"),
    }
    if "This completes Phase 10.3 control-observation freeze." in text:
        status["freeze"] = "complete"
    else:
        status["freeze"] = None
    return status


def _extract_status_value(text: str, key: str) -> str | None:
    prefix = f"- {key}:"
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(prefix):
            return stripped[len(prefix):].strip()
    return None


def _summarize_git_status(lines: list[str]) -> dict[str, Any]:
    return {
        "dirty": bool(lines),
        "line_count": len(lines),
        "sample": lines[:5],
    }


def _build_handoff_summary(
    *,
    current_status: str,
    blocking_issue: str,
    next_action: str,
) -> str:
    return (
        f"{current_status}。"
        f" blocking_issue は {blocking_issue}。"
        f" 次は {next_action}。"
    )


def _read_text_or_empty(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _read_json_or_none(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def _read_latest_jsonl_or_none(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    latest: dict[str, Any] | None = None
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
                latest = data
    return latest
