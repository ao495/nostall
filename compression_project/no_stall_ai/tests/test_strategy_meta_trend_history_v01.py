from __future__ import annotations

import json
from pathlib import Path

from no_stall.strategy_meta_trend_history_v01 import (
    build_strategy_meta_trend_history_row_v01,
    write_strategy_meta_trend_history_entry_v01,
)


def _trend_report() -> dict:
    return {
        "version": "strategy_meta_trend_report_v01",
        "rows_used": 3,
        "meta_assessment_frequency": {"converging": 1, "stable": 1, "diverging": 1},
        "converging_frequency_trend": [
            {"version_tag": "resident-layer-v2.8", "present": True},
            {"version_tag": "resident-layer-v2.9", "present": False},
        ],
        "diverging_frequency_trend": [
            {"version_tag": "resident-layer-v2.8", "present": False},
            {"version_tag": "resident-layer-v2.9", "present": True},
        ],
        "dominant_strategy_persistence": {
            "dominant_strategy_id": "improving",
            "persistence_count": 2,
            "persistence_ratio": 0.6667,
        },
        "stability_score_trend": [
            {"version_tag": "resident-layer-v2.8", "last_stability_score": 3},
            {"version_tag": "resident-layer-v2.9", "last_stability_score": 2},
        ],
        "long_term_drift_movement": {
            "movement": "decreasing",
            "first_drift": 0.06,
            "last_drift": 0.05,
        },
    }


def test_build_strategy_meta_trend_history_row_v01_has_minimal_contract() -> None:
    row = build_strategy_meta_trend_history_row_v01(
        trend_report=_trend_report(),
        version_tag="resident-layer-v2.10",
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert row == {
        "version": "strategy_meta_trend_history_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "version_tag": "resident-layer-v2.10",
        "rows_used": 3,
        "meta_assessment_frequency": {"converging": 1, "stable": 1, "diverging": 1},
        "converging_frequency_trend": [
            {"version_tag": "resident-layer-v2.8", "present": True},
            {"version_tag": "resident-layer-v2.9", "present": False},
        ],
        "diverging_frequency_trend": [
            {"version_tag": "resident-layer-v2.8", "present": False},
            {"version_tag": "resident-layer-v2.9", "present": True},
        ],
        "dominant_strategy_persistence": {
            "dominant_strategy_id": "improving",
            "persistence_count": 2,
            "persistence_ratio": 0.6667,
        },
        "stability_score_trend": [
            {"version_tag": "resident-layer-v2.8", "last_stability_score": 3},
            {"version_tag": "resident-layer-v2.9", "last_stability_score": 2},
        ],
        "long_term_drift_movement": {
            "movement": "decreasing",
            "first_drift": 0.06,
            "last_drift": 0.05,
        },
    }


def test_write_strategy_meta_trend_history_entry_v01_appends_jsonl(tmp_path: Path) -> None:
    log_path = tmp_path / "strategy_meta_trend_history.jsonl"
    write_strategy_meta_trend_history_entry_v01(
        trend_report=_trend_report(),
        version_tag="resident-layer-v2.10",
        log_path=log_path,
        timestamp="2026-05-09T00:00:00+00:00",
    )
    write_strategy_meta_trend_history_entry_v01(
        trend_report={
            **_trend_report(),
            "long_term_drift_movement": {"movement": "increasing"},
        },
        version_tag="resident-layer-v2.10.1",
        log_path=log_path,
        timestamp="2026-05-09T00:01:00+00:00",
    )
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["long_term_drift_movement"]["movement"] == "decreasing"
    assert json.loads(lines[1])["version_tag"] == "resident-layer-v2.10.1"


def test_strategy_meta_trend_history_v01_records_snapshot_without_deployment() -> None:
    row = build_strategy_meta_trend_history_row_v01(
        trend_report=_trend_report(),
        version_tag="resident-layer-v2.10",
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert "strategy_deployment" not in row
    assert "adoption_result" not in row
    assert "rule_update" not in row
    assert "execution_result" not in row
    assert "mutation" not in row
