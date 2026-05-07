from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from no_stall.observation.local_observer_v01 import DEFAULT_PHASE_DOC
from no_stall.observation.local_observer_v02 import (
    DEFAULT_REPORT_GLOBS,
    DEFAULT_STATE_PATHS,
    build_local_observer_v02,
    render_local_observer_markdown_v02,
)


def build_local_observer_v03(
    *,
    previous_latest_report_path: str | None = None,
    previous_summary_path: Path | None = None,
    phase_doc_path: Path = DEFAULT_PHASE_DOC,
    state_paths: list[Path] | None = None,
    report_globs: list[str] | None = None,
    git_status_lines: list[str] | None = None,
) -> dict[str, Any]:
    previous_path = previous_latest_report_path or _read_previous_latest_report_path(
        previous_summary_path
    )
    current_summary = build_local_observer_v02(
        phase_doc_path=phase_doc_path,
        state_paths=state_paths if state_paths is not None else DEFAULT_STATE_PATHS,
        report_globs=report_globs if report_globs is not None else DEFAULT_REPORT_GLOBS,
        git_status_lines=git_status_lines,
    )
    current_path = _latest_report_path(current_summary)
    change = detect_latest_report_change_v03(
        previous_latest_report_path=previous_path,
        current_latest_report_path=current_path,
    )
    next_action = "local_observer_v03 change detection を確認する"
    handoff_summary = _build_handoff_summary_v03(
        current_summary=current_summary,
        change_summary=change["change_summary"],
        recommended_action=change["recommended_action"],
        next_action=next_action,
    )

    return {
        **current_summary,
        "version": "local_observer_v03",
        "next_action": next_action,
        "previous_latest_report": previous_path,
        "change_detected": change["change_detected"],
        "change_summary": change["change_summary"],
        "recommended_action": change["recommended_action"],
        "handoff_summary": handoff_summary,
        "inputs": {
            **current_summary.get("inputs", {}),
            "previous_summary_path": (
                previous_summary_path.as_posix() if previous_summary_path else None
            ),
            "previous_latest_report_path": previous_path,
            "base_version": current_summary["version"],
        },
    }


def detect_latest_report_change_v03(
    *,
    previous_latest_report_path: str | None,
    current_latest_report_path: str | None,
) -> dict[str, Any]:
    previous_path = _normalize_path(previous_latest_report_path)
    current_path = _normalize_path(current_latest_report_path)
    if previous_path is None and current_path is None:
        return {
            "change_detected": False,
            "change_summary": "no latest report available",
            "recommended_action": "keep current handoff_summary",
        }
    if previous_path is None:
        return {
            "change_detected": True,
            "change_summary": f"latest report initialized as {current_path}",
            "recommended_action": "refresh handoff_summary",
        }
    if current_path is None:
        return {
            "change_detected": True,
            "change_summary": f"latest report changed from {previous_path} to none",
            "recommended_action": "refresh handoff_summary",
        }
    if previous_path != current_path:
        return {
            "change_detected": True,
            "change_summary": (
                f"latest report changed from {previous_path} to {current_path}"
            ),
            "recommended_action": "refresh handoff_summary",
        }
    return {
        "change_detected": False,
        "change_summary": f"latest report unchanged: {current_path}",
        "recommended_action": "keep current handoff_summary",
    }


def render_local_observer_markdown_v03(summary: dict[str, Any]) -> str:
    base = render_local_observer_markdown_v02(summary).replace(
        "# local_observer_v02",
        "# local_observer_v03",
        1,
    ).rstrip()
    lines = [
        base,
        "",
        "## Change Detection",
        "",
        f"- previous_latest_report: {summary.get('previous_latest_report') or 'none'}",
        f"- change_detected: {str(bool(summary.get('change_detected'))).lower()}",
        f"- change_summary: {summary.get('change_summary')}",
        f"- recommended_action: {summary.get('recommended_action')}",
        "",
    ]
    return "\n".join(lines)


def write_local_observer_outputs_v03(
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
        out_md.write_text(render_local_observer_markdown_v03(summary), encoding="utf-8")


def _read_previous_latest_report_path(path: Path | None) -> str | None:
    if path is None or not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return None
    return _latest_report_path(data)


def _latest_report_path(summary: dict[str, Any]) -> str | None:
    latest_report = summary.get("latest_report")
    if not isinstance(latest_report, dict):
        return None
    path = latest_report.get("path")
    return str(path) if path else None


def _normalize_path(path: str | None) -> str | None:
    if path is None:
        return None
    normalized = str(path).replace("\\", "/").strip()
    return normalized or None


def _build_handoff_summary_v03(
    *,
    current_summary: dict[str, Any],
    change_summary: str,
    recommended_action: str,
    next_action: str,
) -> str:
    return (
        f"{current_summary['current_status']}。"
        f" blocking_issue は {current_summary['blocking_issue']}。"
        f" 最新reportは {_latest_report_path(current_summary) or 'none'}。"
        f" last_observed_at は {current_summary.get('last_observed_at') or 'none'}。"
        f" change_summary は {change_summary}。"
        f" recommended_action は {recommended_action}。"
        f" 次は {next_action}。"
    )
