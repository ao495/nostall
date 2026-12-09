from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_STRATEGY_META_TREND_HISTORY_LOG = Path("logs/strategy_meta_trend_history_v01.jsonl")


def build_strategy_meta_trend_history_row_v01(
    *,
    trend_report: dict[str, Any],
    version_tag: str | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    return {
        "version": "strategy_meta_trend_history_v01",
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "version_tag": version_tag,
        "rows_used": int(trend_report.get("rows_used") or 0),
        "meta_assessment_frequency": trend_report.get("meta_assessment_frequency") or {},
        "converging_frequency_trend": trend_report.get("converging_frequency_trend") or [],
        "diverging_frequency_trend": trend_report.get("diverging_frequency_trend") or [],
        "dominant_strategy_persistence": trend_report.get("dominant_strategy_persistence") or {},
        "stability_score_trend": trend_report.get("stability_score_trend") or [],
        "long_term_drift_movement": trend_report.get("long_term_drift_movement") or {},
    }


def append_strategy_meta_trend_history_v01(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False, sort_keys=True))
        fp.write("\n")


def write_strategy_meta_trend_history_entry_v01(
    *,
    trend_report: dict[str, Any],
    version_tag: str | None = None,
    log_path: Path = DEFAULT_STRATEGY_META_TREND_HISTORY_LOG,
    timestamp: str | None = None,
) -> dict[str, Any]:
    row = build_strategy_meta_trend_history_row_v01(
        trend_report=trend_report,
        version_tag=version_tag,
        timestamp=timestamp,
    )
    append_strategy_meta_trend_history_v01(log_path, row)
    return row
