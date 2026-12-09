from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_STRATEGY_META_HISTORY_LOG = Path("logs/strategy_meta_history_v01.jsonl")


def build_strategy_meta_history_row_v01(
    *,
    meta_evaluation: dict[str, Any],
    version_tag: str | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    return {
        "version": "strategy_meta_history_v01",
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "version_tag": version_tag,
        "meta_assessment": meta_evaluation.get("meta_assessment"),
        "meta_reason": meta_evaluation.get("meta_reason"),
        "dominant_strategy_id": meta_evaluation.get("dominant_strategy_id"),
        "rows_used": int(meta_evaluation.get("rows_used") or 0),
        "stability_scores": meta_evaluation.get("stability_scores") or [],
        "average_drift_points": meta_evaluation.get("average_drift_points") or [],
    }


def append_strategy_meta_history_v01(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False, sort_keys=True))
        fp.write("\n")


def write_strategy_meta_history_entry_v01(
    *,
    meta_evaluation: dict[str, Any],
    version_tag: str | None = None,
    log_path: Path = DEFAULT_STRATEGY_META_HISTORY_LOG,
    timestamp: str | None = None,
) -> dict[str, Any]:
    row = build_strategy_meta_history_row_v01(
        meta_evaluation=meta_evaluation,
        version_tag=version_tag,
        timestamp=timestamp,
    )
    append_strategy_meta_history_v01(log_path, row)
    return row
