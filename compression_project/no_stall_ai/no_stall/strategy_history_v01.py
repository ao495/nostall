from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_STRATEGY_HISTORY_LOG = Path("logs/strategy_history_v01.jsonl")


def build_strategy_history_row_v01(
    *,
    comparison_result: dict[str, Any],
    version_tag: str | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    comparison_summary = (
        comparison_result.get("comparison_summary")
        if isinstance(comparison_result.get("comparison_summary"), dict)
        else {}
    )
    ranked_strategies = (
        comparison_result.get("ranked_strategies")
        if isinstance(comparison_result.get("ranked_strategies"), list)
        else []
    )
    return {
        "version": "strategy_history_v01",
        "timestamp": timestamp or datetime.now(timezone.utc).isoformat(),
        "version_tag": version_tag,
        "strategy_count": int(comparison_result.get("strategy_count") or 0),
        "best_strategy_id": comparison_summary.get("best_strategy_id"),
        "best_trend_assessment": comparison_summary.get("best_trend_assessment"),
        "comparison_reason": comparison_summary.get("comparison_reason"),
        "ranked_strategies_summary": build_ranked_strategies_summary_v01(ranked_strategies),
    }


def build_ranked_strategies_summary_v01(ranked_strategies: list[Any]) -> list[dict[str, Any]]:
    summary: list[dict[str, Any]] = []
    for strategy in ranked_strategies:
        if not isinstance(strategy, dict):
            continue
        summary.append(
            {
                "strategy_id": strategy.get("strategy_id"),
                "trend_assessment": strategy.get("trend_assessment"),
                "stability_score": int(strategy.get("stability_score") or 0),
                "average_drift": float(strategy.get("average_drift") or 0.0),
                "candidate_for_adoption_count": int(
                    strategy.get("candidate_for_adoption_count") or 0
                ),
                "reject_change_count": int(strategy.get("reject_change_count") or 0),
            }
        )
    return summary


def append_strategy_history_v01(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False, sort_keys=True))
        fp.write("\n")


def write_strategy_history_entry_v01(
    *,
    comparison_result: dict[str, Any],
    version_tag: str | None = None,
    log_path: Path = DEFAULT_STRATEGY_HISTORY_LOG,
    timestamp: str | None = None,
) -> dict[str, Any]:
    row = build_strategy_history_row_v01(
        comparison_result=comparison_result,
        version_tag=version_tag,
        timestamp=timestamp,
    )
    append_strategy_history_v01(log_path, row)
    return row
