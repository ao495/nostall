from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_auto_threshold_tuner_v201 import (
    DEFAULT_MERGE_THRESHOLD,
    DEFAULT_STD_THRESHOLD,
    build_auto_threshold_tuner_v201,
)


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_tuner_skips_when_missing_history_is_high(tmp_path: Path) -> None:
    alerts = tmp_path / "scheduler_alerts.json"
    alerts_hist = tmp_path / "scheduler_alerts.jsonl"
    parallel_hist = tmp_path / "parallel_outputs_history_v05.jsonl"
    out_thresholds = tmp_path / "auto_thresholds_v201.json"
    out_report = tmp_path / "auto_threshold_tuning_report_v201.json"

    _write_json(
        alerts,
        {
            "window_days": 7,
            "metrics": {"history_missing_count": 5},
        },
    )
    _write_jsonl(alerts_hist, [{"alert_triggered": True, "false_positive": False}])
    _write_jsonl(
        parallel_hist,
        [
            {"integration_merges": 1, "centroid_distance_std_avg": 0.1},
            {"integration_merges": 2, "centroid_distance_std_avg": 0.2},
            {"integration_merges": 1, "centroid_distance_std_avg": 0.15},
        ],
    )

    result = build_auto_threshold_tuner_v201(
        scheduler_alerts_json=alerts,
        scheduler_alerts_history_jsonl=alerts_hist,
        parallel_outputs_history_jsonl=parallel_hist,
        output_thresholds_json=out_thresholds,
        output_report_json=out_report,
        allow_missing_limit=2,
    )
    thresholds = result["thresholds"]
    assert thresholds["skip_tuning"] is True
    assert thresholds["tuned"] is False
    assert thresholds["merge_spike_ratio_threshold"] == DEFAULT_MERGE_THRESHOLD
    assert thresholds["std_spike_sigma_threshold"] == DEFAULT_STD_THRESHOLD


def test_tuner_updates_thresholds_when_history_is_ready(tmp_path: Path) -> None:
    alerts = tmp_path / "scheduler_alerts.json"
    alerts_hist = tmp_path / "scheduler_alerts.jsonl"
    parallel_hist = tmp_path / "parallel_outputs_history_v05.jsonl"
    out_thresholds = tmp_path / "auto_thresholds_v201.json"
    out_report = tmp_path / "auto_threshold_tuning_report_v201.json"

    _write_json(
        alerts,
        {
            "window_days": 7,
            "metrics": {"history_missing_count": 1},
        },
    )
    _write_jsonl(
        alerts_hist,
        [
            {"alert_triggered": False, "false_positive": False},
            {"alert_triggered": True, "false_positive": False},
        ],
    )
    _write_jsonl(
        parallel_hist,
        [
            {"integration_merges": 1, "centroid_distance_std_avg": 0.10},
            {"integration_merges": 1, "centroid_distance_std_avg": 0.10},
            {"integration_merges": 1, "centroid_distance_std_avg": 0.11},
            {"integration_merges": 2, "centroid_distance_std_avg": 0.14},
            {"integration_merges": 3, "centroid_distance_std_avg": 0.20},
            {"integration_merges": 2, "centroid_distance_std_avg": 0.15},
            {"integration_merges": 4, "centroid_distance_std_avg": 0.28},
        ],
    )

    result = build_auto_threshold_tuner_v201(
        scheduler_alerts_json=alerts,
        scheduler_alerts_history_jsonl=alerts_hist,
        parallel_outputs_history_jsonl=parallel_hist,
        output_thresholds_json=out_thresholds,
        output_report_json=out_report,
        allow_missing_limit=2,
    )
    thresholds = result["thresholds"]
    report = result["report"]
    assert thresholds["skip_tuning"] is False
    assert thresholds["tuned"] is True
    assert thresholds["merge_spike_ratio_threshold"] >= 0.20
    assert thresholds["std_spike_sigma_threshold"] >= 1.00
    assert report["status"] == "tuned"

