from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_observation_alerts_v101 import build_observation_alerts


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_history_validator_detects_missing_day(tmp_path: Path) -> None:
    scheduler_history = tmp_path / "scheduler_history.jsonl"
    parallel_history = tmp_path / "parallel_outputs_history_v05.jsonl"
    alerts_json = tmp_path / "scheduler_alerts.json"
    alerts_hist = tmp_path / "scheduler_alerts.jsonl"
    validator_json = tmp_path / "history_validator_report.json"
    precision_json = tmp_path / "alert_precision_summary.json"

    d0 = date(2026, 2, 17)
    # 2/18 intentionally missing.
    _write_jsonl(
        scheduler_history,
        [{"date": d0.isoformat()}, {"date": (d0.replace(day=19)).isoformat()}],
    )
    _write_jsonl(
        parallel_history,
        [
            {"timestamp": "2026-02-19T00:00:00+00:00", "integration_merges": 1, "centroid_distance_std_avg": 0.1}
        ],
    )

    build_observation_alerts(
        scheduler_history_jsonl=scheduler_history,
        parallel_outputs_history_jsonl=parallel_history,
        output_alerts_json=alerts_json,
        output_alerts_history_jsonl=alerts_hist,
        output_validator_report_json=validator_json,
        output_precision_summary_json=precision_json,
        window_days=3,
    )

    payload = json.loads(alerts_json.read_text(encoding="utf-8"))
    report = json.loads(validator_json.read_text(encoding="utf-8"))
    assert payload["missing_history"] is True
    assert report["missing_count"] == 1
    assert "2026-02-18" in report["missing_dates"]

