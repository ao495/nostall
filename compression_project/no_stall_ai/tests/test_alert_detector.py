from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_observation_alerts_v101 import build_observation_alerts


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_alert_detector_merge_and_std_spike(tmp_path: Path) -> None:
    scheduler_history = tmp_path / "scheduler_history.jsonl"
    parallel_history = tmp_path / "parallel_outputs_history_v05.jsonl"
    alerts_json = tmp_path / "scheduler_alerts.json"
    alerts_hist = tmp_path / "scheduler_alerts.jsonl"
    validator_json = tmp_path / "history_validator_report.json"
    precision_json = tmp_path / "alert_precision_summary.json"

    base_day = date(2026, 2, 17)
    _write_jsonl(
        scheduler_history,
        [{"date": (base_day + timedelta(days=i)).isoformat()} for i in range(4)],
    )
    _write_jsonl(
        parallel_history,
        [
            {
                "timestamp": f"2026-02-{17+i:02d}T00:00:00+00:00",
                "integration_merges": v_merge,
                "centroid_distance_std_avg": v_std,
            }
            for i, (v_merge, v_std) in enumerate([(1, 0.10), (1, 0.10), (1, 0.10), (3, 0.80)])
        ],
    )

    build_observation_alerts(
        scheduler_history_jsonl=scheduler_history,
        parallel_outputs_history_jsonl=parallel_history,
        output_alerts_json=alerts_json,
        output_alerts_history_jsonl=alerts_hist,
        output_validator_report_json=validator_json,
        output_precision_summary_json=precision_json,
        window_days=4,
    )

    payload = json.loads(alerts_json.read_text(encoding="utf-8"))
    assert payload["merge_spike"] is True
    assert payload["std_spike"] is True
    assert payload["missing_history"] is False
