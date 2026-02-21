from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_parallel_decision_v03_panel(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    evolution = tmp_path / "evolution_control_decision.json"
    pd_v03 = tmp_path / "decision_plan_v03.json"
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
    evolution.write_text(
        json.dumps({"mode": "normal", "targets": {}, "signals": {}, "trend": {}, "risk_flags": []}),
        encoding="utf-8",
    )
    pd_v03.write_text(
        json.dumps(
            {
                "selected_proposal": {"id": "balanced", "score": 0.901},
                "ranked_proposals": [
                    {"name": "balanced", "score": 0.901, "base_score": 0.850, "quality_adjustment": 0.051},
                    {"name": "safety", "score": 0.877, "base_score": 0.840, "quality_adjustment": 0.037},
                ],
                "snapshot_quality": {
                    "design": {"stability_score": 0.92, "drift_score": 0.10, "risk_score": 0.21},
                    "implement": {"stability_score": 0.88, "drift_score": 0.14, "risk_score": 0.24},
                    "test": {"stability_score": 0.90, "drift_score": 0.12, "risk_score": 0.22},
                },
                "weights_before": {"alpha": 1.0, "beta": 0.5, "gamma": 0.7},
                "weights_after": {"alpha": 1.1, "beta": 0.45, "gamma": 0.75},
                "meta": {"version": "v0.3"},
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
        parallel_decision_v03_json=pd_v03,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Parallel Decision Correlation Panel (v0.4)" in html
    assert "balanced" in html
    assert "1.0000 → 1.1000" in html
    assert "0.5000 → 0.4500" in html
    assert "0.7000 → 0.7500" in html
    assert "+0.100000" in html
    assert "-0.050000" in html
    assert "0.900000" in html  # avg_stability
    assert "0.120000" in html  # avg_drift
    assert "0.223333" in html  # avg_risk
    assert "v0.3" in html
