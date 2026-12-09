from __future__ import annotations

import json
from pathlib import Path

from no_stall.strategy_meta_stability_history_v01 import (
    build_strategy_meta_stability_history_row_v01,
    write_strategy_meta_stability_history_entry_v01,
)


def _stability_evaluation() -> dict:
    return {
        "version": "strategy_meta_stability_evaluator_v01",
        "stability_assessment": "gradually_stabilizing",
        "stability_reason": "persistence improves while drift avoids upward movement",
        "rows_used": 3,
        "dominant_strategy_persistence_points": [0.4, 0.6, 0.7],
        "drift_movements": ["decreasing", "flat", "flat"],
        "diverging_counts": [1, 1, 0],
    }


def test_build_strategy_meta_stability_history_row_v01_has_minimal_contract() -> None:
    row = build_strategy_meta_stability_history_row_v01(
        stability_evaluation=_stability_evaluation(),
        version_tag="resident-layer-v2.12",
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert row == {
        "version": "strategy_meta_stability_history_v01",
        "timestamp": "2026-05-09T00:00:00+00:00",
        "version_tag": "resident-layer-v2.12",
        "stability_assessment": "gradually_stabilizing",
        "stability_reason": "persistence improves while drift avoids upward movement",
        "rows_used": 3,
        "dominant_strategy_persistence_points": [0.4, 0.6, 0.7],
        "drift_movements": ["decreasing", "flat", "flat"],
        "diverging_counts": [1, 1, 0],
    }


def test_write_strategy_meta_stability_history_entry_v01_appends_jsonl(
    tmp_path: Path,
) -> None:
    log_path = tmp_path / "strategy_meta_stability_history.jsonl"
    write_strategy_meta_stability_history_entry_v01(
        stability_evaluation=_stability_evaluation(),
        version_tag="resident-layer-v2.12",
        log_path=log_path,
        timestamp="2026-05-09T00:00:00+00:00",
    )
    write_strategy_meta_stability_history_entry_v01(
        stability_evaluation={
            **_stability_evaluation(),
            "stability_assessment": "highly_stable",
        },
        version_tag="resident-layer-v2.12.1",
        log_path=log_path,
        timestamp="2026-05-09T00:01:00+00:00",
    )
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["stability_assessment"] == "gradually_stabilizing"
    assert json.loads(lines[1])["version_tag"] == "resident-layer-v2.12.1"


def test_strategy_meta_stability_history_v01_records_without_deployment() -> None:
    row = build_strategy_meta_stability_history_row_v01(
        stability_evaluation=_stability_evaluation(),
        version_tag="resident-layer-v2.12",
        timestamp="2026-05-09T00:00:00+00:00",
    )
    assert "strategy_deployment" not in row
    assert "adoption_result" not in row
    assert "rule_update" not in row
    assert "execution_result" not in row
    assert "mutation" not in row
