from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_includes_decision_trace_panel(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}), encoding="utf-8")
    plan.write_text(
        json.dumps(
            {
                "inputs": {"zero_api_match_rate": 0.75},
                "proposed_changes": [],
                "decision_trace": {
                    "weights": {"drift_variance": 0.42, "match_rate": 0.18},
                    "components": {"drift_variance": 1.2, "match_rate": 0.1},
                    "weighted_score": 0.355,
                    "final_shift_minutes": 15,
                    "reason": "drift_variance_high",
                    "weight_update": {"applied": True, "reason": "history_success_alignment", "alpha": 0.05},
                },
            }
        ),
        encoding="utf-8",
    )
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text(
        '{"date":"2026-02-19","decision_trace_weighted_score":0.355,"decision_trace_final_shift_minutes":15,"decision_trace_drift_sensor":0.42,"decision_trace_variance_sensor":0.18,"decision_trace_contradiction_sensor":0.07,"decision_trace_reason":"drift_variance_high","decision_trace_components":{"drift_variance":1.2}}\n',
        encoding="utf-8",
    )

    build_scheduler_dashboard(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        history_jsonl=history,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Decision Trace" in html
    assert "decisionTraceChart" in html
    assert "weighted_scores" in html
    assert "final_shifts" in html
    assert "drift_sensor" in html
    assert "variance_sensor" in html
    assert "contradiction_sensor" in html
    assert "Drift Sensor" in html
    assert "Variance Sensor" in html
    assert "Contradiction Sensor" in html
    assert "Weight Update (v1.6 Self-Tuning)" in html
    assert "Alpha Timeline (7–14 days)" in html
    assert "weighted_score" in html
    assert "final_shift_minutes" in html
    assert "drift_variance_high" in html
