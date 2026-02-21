from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_observation_alerts_v101 import build_observation_alerts


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_alert_precision_false_positive_is_tracked(tmp_path: Path) -> None:
    scheduler_history = tmp_path / "scheduler_history.jsonl"
    parallel_history = tmp_path / "parallel_outputs_history_v05.jsonl"
    alerts_json = tmp_path / "scheduler_alerts.json"
    alerts_hist = tmp_path / "scheduler_alerts.jsonl"
    validator_json = tmp_path / "history_validator_report.json"
    precision_json = tmp_path / "alert_precision_summary.json"

    base_day = date(2026, 2, 17)
    _write_jsonl(
        scheduler_history,
        [{"date": (base_day + timedelta(days=i)).isoformat()} for i in range(5)],
    )

    # Run-1: force alert.
    _write_jsonl(
        parallel_history,
        [
            {"timestamp": "2026-02-17T00:00:00+00:00", "integration_merges": 1, "centroid_distance_std_avg": 0.1},
            {"timestamp": "2026-02-18T00:00:00+00:00", "integration_merges": 1, "centroid_distance_std_avg": 0.1},
            {"timestamp": "2026-02-19T00:00:00+00:00", "integration_merges": 1, "centroid_distance_std_avg": 0.1},
            {"timestamp": "2026-02-20T00:00:00+00:00", "integration_merges": 4, "centroid_distance_std_avg": 0.9},
        ],
    )
    build_observation_alerts(
        scheduler_history_jsonl=scheduler_history,
        parallel_outputs_history_jsonl=parallel_history,
        output_alerts_json=alerts_json,
        output_alerts_history_jsonl=alerts_hist,
        output_validator_report_json=validator_json,
        output_precision_summary_json=precision_json,
        window_days=5,
    )

    # Run-2: no alert -> previous alert becomes false_positive=True.
    _write_jsonl(
        parallel_history,
        [
            {"timestamp": "2026-02-18T00:00:00+00:00", "integration_merges": 1, "centroid_distance_std_avg": 0.1},
            {"timestamp": "2026-02-19T00:00:00+00:00", "integration_merges": 1, "centroid_distance_std_avg": 0.1},
            {"timestamp": "2026-02-20T00:00:00+00:00", "integration_merges": 1, "centroid_distance_std_avg": 0.1},
            {"timestamp": "2026-02-21T00:00:00+00:00", "integration_merges": 1, "centroid_distance_std_avg": 0.1},
        ],
    )
    build_observation_alerts(
        scheduler_history_jsonl=scheduler_history,
        parallel_outputs_history_jsonl=parallel_history,
        output_alerts_json=alerts_json,
        output_alerts_history_jsonl=alerts_hist,
        output_validator_report_json=validator_json,
        output_precision_summary_json=precision_json,
        window_days=5,
    )

    rows = []
    for line in alerts_hist.read_text(encoding="utf-8").splitlines():
        rows.append(json.loads(line))
    assert len(rows) == 2
    assert rows[0]["alert_triggered"] is True
    assert rows[0]["false_positive"] is True

    summary = json.loads(precision_json.read_text(encoding="utf-8"))
    assert summary["evaluated_alerts"] == 1
    assert summary["false_positive_count"] == 1
    assert summary["false_positive_rate"] == 1.0
