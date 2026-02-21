from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_parallel_decision_v02_panel(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    evolution = tmp_path / "evolution_control_decision.json"
    pd_v02 = tmp_path / "decision_plan_v02.json"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(
        json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}),
        encoding="utf-8",
    )
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": []}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    history.write_text(json.dumps({"date": "2026-02-19"}) + "\n", encoding="utf-8")
    mini_trace.write_text("", encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "errors": [], "warnings": []}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0, "guard_reasons": []}), encoding="utf-8")
    evolution.write_text(json.dumps({"mode": "normal", "targets": {}, "signals": {}, "trend": {}, "risk_flags": []}), encoding="utf-8")
    pd_v02.write_text(
        json.dumps(
            {
                "selected": {"id": "safety_first", "score": 0.8123},
                "ranked": [
                    {"name": "safety_first", "score": 0.8123, "base_score": 0.7000, "quality_adjustment": 0.1123},
                    {"name": "balanced", "score": 0.7900, "base_score": 0.7100, "quality_adjustment": 0.0800},
                ],
                "snapshot_quality": {
                    "design": {"stability_score": 0.90, "drift_score": 0.10, "risk_score": 0.30},
                    "implement": {"stability_score": 0.80, "drift_score": 0.20, "risk_score": 0.40},
                    "test": {"stability_score": 0.85, "drift_score": 0.15, "risk_score": 0.35},
                },
                "meta": {"version": "v0.2"},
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
        evolution_control_json=evolution,
        parallel_decision_v02_json=pd_v02,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Parallel Decision KPI (v0.2)" in html
    assert "selected proposal" in html
    assert "safety_first" in html
    assert "parallel_decision_version" in html
    assert "0.850000" in html  # avg_stability
    assert "0.150000" in html  # avg_drift
    assert "0.350000" in html  # avg_risk

