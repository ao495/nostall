from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_STRATEGY_META_STABILITY_HISTORY_LOG = Path(
    "logs/strategy_meta_stability_history_v01.jsonl"
)


def build_strategy_meta_stability_history_row_v01(
    *,
    stability_evaluation: dict[str, Any],
    version_tag: str | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    return {
        "version": "strategy_meta_stability_history_v01",
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "version_tag": version_tag,
        "stability_assessment": stability_evaluation.get("stability_assessment"),
        "stability_reason": stability_evaluation.get("stability_reason"),
        "rows_used": int(stability_evaluation.get("rows_used") or 0),
        "dominant_strategy_persistence_points": stability_evaluation.get(
            "dominant_strategy_persistence_points"
        )
        or [],
        "drift_movements": stability_evaluation.get("drift_movements") or [],
        "diverging_counts": stability_evaluation.get("diverging_counts") or [],
    }


def append_strategy_meta_stability_history_v01(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False, sort_keys=True))
        fp.write("\n")


def write_strategy_meta_stability_history_entry_v01(
    *,
    stability_evaluation: dict[str, Any],
    version_tag: str | None = None,
    log_path: Path = DEFAULT_STRATEGY_META_STABILITY_HISTORY_LOG,
    timestamp: str | None = None,
) -> dict[str, Any]:
    row = build_strategy_meta_stability_history_row_v01(
        stability_evaluation=stability_evaluation,
        version_tag=version_tag,
        timestamp=timestamp,
    )
    append_strategy_meta_stability_history_v01(log_path, row)
    return row
