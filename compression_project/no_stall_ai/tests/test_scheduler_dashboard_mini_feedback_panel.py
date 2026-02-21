from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_includes_mini_feedback_panel(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}), encoding="utf-8")
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": []}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text("", encoding="utf-8")
    mini_trace.write_text("", encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "errors": [], "warnings": []}), encoding="utf-8")
    mini_feedback.write_text(
        json.dumps(
            {
                "applied": True,
                "beta": 0.03,
                "guard_reasons": [],
                "inputs": {"health_green": True, "scheduler_drift_7d": 0.1},
                "mini_success_components": {"match_rate": 0.7},
                "weight_update": {"delta": {"match_rate": 0.01}},
                "law_template_source_summary": {
                    "latest_source": "external",
                    "external_ratio": 0.75,
                    "counts": {"internal": 1, "external": 3},
                },
                "sensor_stability": {"latest": 0.84, "avg_7d": 0.79, "min": 0.55, "max": 0.92, "count": 20},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        mini_trace_jsonl=mini_trace,
        mini_trace_health_json=mini_health,
        mini_feedback_json=mini_feedback,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Mini Feedback (v1.9)" in html
    assert "feedback_applied" in html
    assert "mini_success_components" in html
    assert "weight_delta" in html
    assert "law_template_source" in html
    assert "external_ratio" in html
    assert "external" in html
    assert "sensor_stability_latest" in html
    assert "sensor_stability_avg_7d" in html
    assert "sensor_stability_summary" in html
    assert "0.030" in html

