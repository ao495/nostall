from __future__ import annotations

import json
from glob import glob
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from no_stall.observation.local_observer_v01 import (
    DEFAULT_PHASE_DOC,
    build_from_paths_v01,
)


DEFAULT_STATE_PATHS = [
    Path("no_stall/loop/loop_state_v01.json"),
]
DEFAULT_REPORT_GLOBS = [
    "reports/phase10_case_classify_*_run_report_v01.json",
    "reports/phase10_unlock_report_v01.json",
    "reports/local_observer_v01.json",
]


def build_local_observer_v02(
    *,
    phase_doc_path: Path = DEFAULT_PHASE_DOC,
    state_paths: list[Path] | None = None,
    report_globs: list[str] | None = None,
    git_status_lines: list[str] | None = None,
) -> dict[str, Any]:
    base_summary = build_from_paths_v01(
        phase_doc_path=phase_doc_path,
        git_status_lines=git_status_lines,
    )
    observations = collect_freshness_v02(
        state_paths=state_paths if state_paths is not None else DEFAULT_STATE_PATHS,
        report_globs=report_globs if report_globs is not None else DEFAULT_REPORT_GLOBS,
    )
    latest_report = select_latest_report_v02(observations)
    last_observed_at = _latest_mtime_iso(observations)
    next_action = "local_observer_v02 report freshness detection を確認する"
    handoff_summary = _build_handoff_summary_v02(
        base_summary=base_summary,
        latest_report=latest_report,
        last_observed_at=last_observed_at,
        next_action=next_action,
    )

    return {
        "version": "local_observer_v02",
        "current_status": base_summary["current_status"],
        "blocking_issue": base_summary["blocking_issue"],
        "next_action": next_action,
        "last_observed_at": last_observed_at,
        "latest_report": latest_report,
        "handoff_summary": handoff_summary,
        "freshness": observations,
        "inputs": {
            "phase_doc": phase_doc_path.as_posix(),
            "state_paths": [path.as_posix() for path in (state_paths or DEFAULT_STATE_PATHS)],
            "report_globs": list(report_globs or DEFAULT_REPORT_GLOBS),
            "base_version": base_summary["version"],
        },
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def collect_freshness_v02(
    *,
    state_paths: list[Path],
    report_globs: list[str],
) -> list[dict[str, Any]]:
    observations: list[dict[str, Any]] = []
    seen: set[Path] = set()
    for path in state_paths:
        resolved = Path(path)
        if resolved in seen:
            continue
        seen.add(resolved)
        item = _file_observation(resolved, kind="state")
        if item:
            observations.append(item)

    for pattern in report_globs:
        for path in sorted(Path(match) for match in glob(pattern)):
            if path in seen:
                continue
            seen.add(path)
            item = _file_observation(path, kind="report")
            if item:
                observations.append(item)
    return sorted(
        observations,
        key=lambda item: (float(item["mtime_epoch"]), str(item["path"])),
        reverse=True,
    )


def select_latest_report_v02(observations: list[dict[str, Any]]) -> dict[str, Any] | None:
    reports = [item for item in observations if item.get("kind") == "report"]
    if not reports:
        return None
    latest = max(reports, key=lambda item: (float(item["mtime_epoch"]), str(item["path"])))
    return {
        "path": latest["path"],
        "mtime": latest["mtime"],
        "mtime_epoch": latest["mtime_epoch"],
    }


def render_local_observer_markdown_v02(summary: dict[str, Any]) -> str:
    latest_report = summary.get("latest_report") or {}
    latest_report_path = latest_report.get("path") if isinstance(latest_report, dict) else None
    lines = [
        "# local_observer_v02",
        "",
        f"- current_status: {summary.get('current_status')}",
        f"- blocking_issue: {summary.get('blocking_issue')}",
        f"- next_action: {summary.get('next_action')}",
        f"- last_observed_at: {summary.get('last_observed_at')}",
        f"- latest_report: {latest_report_path or 'none'}",
        "",
        "## Handoff Summary",
        "",
        str(summary.get("handoff_summary") or ""),
        "",
    ]
    return "\n".join(lines)


def write_local_observer_outputs_v02(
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
        out_md.write_text(render_local_observer_markdown_v02(summary), encoding="utf-8")


def _file_observation(path: Path, *, kind: str) -> dict[str, Any] | None:
    if not path.exists() or not path.is_file():
        return None
    stat = path.stat()
    return {
        "kind": kind,
        "path": path.as_posix(),
        "mtime": _iso_from_epoch(stat.st_mtime),
        "mtime_epoch": stat.st_mtime,
        "size_bytes": stat.st_size,
    }


def _latest_mtime_iso(observations: list[dict[str, Any]]) -> str | None:
    if not observations:
        return None
    latest = max(observations, key=lambda item: float(item["mtime_epoch"]))
    return str(latest["mtime"])


def _build_handoff_summary_v02(
    *,
    base_summary: dict[str, Any],
    latest_report: dict[str, Any] | None,
    last_observed_at: str | None,
    next_action: str,
) -> str:
    latest_path = latest_report["path"] if latest_report else "none"
    return (
        f"{base_summary['current_status']}。"
        f" blocking_issue は {base_summary['blocking_issue']}。"
        f" 最新reportは {latest_path}。"
        f" last_observed_at は {last_observed_at or 'none'}。"
        f" 次は {next_action}。"
    )


def _iso_from_epoch(epoch_seconds: float) -> str:
    return datetime.fromtimestamp(epoch_seconds, tz=timezone.utc).isoformat()
