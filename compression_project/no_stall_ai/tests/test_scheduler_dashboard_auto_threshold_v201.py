from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_renders_auto_threshold_card(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    out = tmp_path / "scheduler_dashboard.html"
    alerts = tmp_path / "scheduler_alerts.json"
    alerts_hist = tmp_path / "scheduler_alerts.jsonl"
    validator = tmp_path / "history_validator_report.json"
    precision = tmp_path / "alert_precision_summary.json"
    thresholds = tmp_path / "auto_thresholds_v201.json"
    report = tmp_path / "auto_threshold_tuning_report_v201.json"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(
        json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}),
        encoding="utf-8",
    )
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": []}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text(json.dumps({"date": "2026-02-20"}, ensure_ascii=False) + "\n", encoding="utf-8")
    alerts.write_text(
        json.dumps({"alert_triggered": True, "window_days": 7, "metrics": {"history_missing_count": 5}}),
        encoding="utf-8",
    )
    alerts_hist.write_text(json.dumps({"alert_triggered": True, "false_positive": False}) + "\n", encoding="utf-8")
    validator.write_text(json.dumps({"missing_count": 5}, ensure_ascii=False), encoding="utf-8")
    precision.write_text(
        json.dumps({"false_positive_rate": 0.0, "evaluated_alerts": 1}, ensure_ascii=False),
        encoding="utf-8",
    )
    thresholds.write_text(
        json.dumps(
            {
                "merge_spike_ratio_threshold": 0.42,
                "std_spike_sigma_threshold": 1.75,
                "skip_tuning": True,
                "tuned": False,
                "reason": "insufficient_history",
                "timestamp": "2026-02-20T12:00:00+00:00",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    report.write_text(json.dumps({"history_missing_count": 5}, ensure_ascii=False), encoding="utf-8")

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        scheduler_alerts_json=alerts,
        scheduler_alerts_history_jsonl=alerts_hist,
        history_validator_report_json=validator,
        alert_precision_summary_json=precision,
        auto_thresholds_json=thresholds,
        auto_threshold_report_json=report,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Auto Threshold Tuning (Gen2 v2.01)" in html
    assert "merge_spike_threshold" in html
    assert "std_spike_threshold" in html
    assert "insufficient_history" in html

