from __future__ import annotations

import json
from pathlib import Path

from no_stall.strategy_history_v01 import (
    build_ranked_strategies_summary_v01,
    build_strategy_history_row_v01,
    write_strategy_history_entry_v01,
)


def _comparison_result() -> dict:
    return {
        "version": "rule_strategy_comparison_v01",
        "strategy_count": 2,
        "ranked_strategies": [
            {
                "strategy_id": "improving",
                "trend_assessment": "improving",
                "stability_score": 3,
                "average_drift": 0.07,
                "candidate_for_adoption_count": 3,
                "reject_change_count": 0,
            },
            {
                "strategy_id": "unstable",
                "trend_assessment": "unstable",
                "stability_score": 0,
                "average_drift": 0.3,
                "candidate_for_adoption_count": 1,
                "reject_change_count": 2,
            },
        ],
        "comparison_summary": {
            "best_strategy_id": "improving",
            "best_trend_assessment": "improving",
            "comparison_reason": (
                "improving ranked highest by stability_score=3 and average_drift=0.07"
            ),
        },
    }


def test_build_strategy_history_row_v01_has_minimal_contract() -> None:
    row = build_strategy_history_row_v01(
        comparison_result=_comparison_result(),
        version_tag="resident-layer-v2.5",
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert row == {
        "version": "strategy_history_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "version_tag": "resident-layer-v2.5",
        "strategy_count": 2,
        "best_strategy_id": "improving",
        "best_trend_assessment": "improving",
        "comparison_reason": (
            "improving ranked highest by stability_score=3 and average_drift=0.07"
        ),
        "ranked_strategies_summary": [
            {
                "strategy_id": "improving",
                "trend_assessment": "improving",
                "stability_score": 3,
                "average_drift": 0.07,
                "candidate_for_adoption_count": 3,
                "reject_change_count": 0,
            },
            {
                "strategy_id": "unstable",
                "trend_assessment": "unstable",
                "stability_score": 0,
                "average_drift": 0.3,
                "candidate_for_adoption_count": 1,
                "reject_change_count": 2,
            },
        ],
    }


def test_build_ranked_strategies_summary_v01_ignores_invalid_items() -> None:
    summary = build_ranked_strategies_summary_v01(
        [
            {
                "strategy_id": "candidate",
                "trend_assessment": "stabilizing",
                "stability_score": 2,
                "average_drift": 0.02,
            },
            "invalid",
        ]
    )
    assert summary == [
        {
            "strategy_id": "candidate",
            "trend_assessment": "stabilizing",
            "stability_score": 2,
            "average_drift": 0.02,
            "candidate_for_adoption_count": 0,
            "reject_change_count": 0,
        }
    ]


def test_write_strategy_history_entry_v01_appends_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "strategy_history.jsonl"
    write_strategy_history_entry_v01(
        comparison_result=_comparison_result(),
        version_tag="resident-layer-v2.5",
        log_path=log_path,
        timestamp="2026-05-09T00:00:00+00:00",
    )
    write_strategy_history_entry_v01(
        comparison_result={
            **_comparison_result(),
            "comparison_summary": {
                "best_strategy_id": "stabilizing",
                "best_trend_assessment": "stabilizing",
            },
        },
        version_tag="resident-layer-v2.5.1",
        log_path=log_path,
        timestamp="2026-05-09T00:01:00+00:00",
    )
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["best_strategy_id"] == "improving"
    assert json.loads(lines[1])["version_tag"] == "resident-layer-v2.5.1"


def test_strategy_history_v01_records_comparison_without_deployment_or_execution() -> None:
    row = build_strategy_history_row_v01(
        comparison_result=_comparison_result(),
        version_tag="resident-layer-v2.5",
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert "strategy_deployment" not in row
    assert "adoption_result" not in row
    assert "rule_update" not in row
    assert "execution_result" not in row
    assert "mutation" not in row
