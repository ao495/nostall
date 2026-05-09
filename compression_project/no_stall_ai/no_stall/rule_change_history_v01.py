from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_RULE_CHANGE_HISTORY_LOG = Path("logs/rule_change_history_v01.jsonl")


def build_rule_change_history_row_v01(
    *,
    review_report: dict[str, Any],
    version_tag: str | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    return {
        "version": "rule_change_history_v01",
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "version_tag": version_tag,
        "source": review_report.get("source"),
        "drift_summary": review_report.get("drift_summary") or {},
        "evaluation": review_report.get("evaluation") or {},
        "recommendation": review_report.get("recommendation") or {},
        "changed_rows_summary": review_report.get("changed_rows_summary") or [],
    }


def append_rule_change_history_v01(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False, sort_keys=True))
        fp.write("\n")


def write_rule_change_history_entry_v01(
    *,
    review_report: dict[str, Any],
    version_tag: str | None = None,
    log_path: Path = DEFAULT_RULE_CHANGE_HISTORY_LOG,
    timestamp: str | None = None,
) -> dict[str, Any]:
    row = build_rule_change_history_row_v01(
        review_report=review_report,
        version_tag=version_tag,
        timestamp=timestamp,
    )
    append_rule_change_history_v01(log_path, row)
    return row
