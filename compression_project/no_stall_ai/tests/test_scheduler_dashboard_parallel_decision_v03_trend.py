from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_parallel_decision_v03_weight_trend(tmp_path: Path) -> None:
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
    pd_hist = tmp_path / "parallel_decision_history_v01.jsonl"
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
                "selected": {"id": "balanced", "score": 0.901},
                "ranked": [],
                "snapshot_quality": {},
                "weights_before": {"alpha": 1.0, "beta": 0.5, "gamma": 0.7},
                "weights_after": {"alpha": 1.1, "beta": 0.45, "gamma": 0.75},
                "meta": {"version": "v0.3"},
            }
        ),
        encoding="utf-8",
    )
    pd_hist_rows = [
        {"timestamp": "2026-02-13T00:00:00+00:00", "weights_after": {"alpha": 1.00, "beta": 0.50, "gamma": 0.70}, "avg_stability": 0.90, "avg_drift": 0.20, "avg_risk": 0.30},
        {"timestamp": "2026-02-14T00:00:00+00:00", "weights_after": {"alpha": 1.02, "beta": 0.49, "gamma": 0.71}, "avg_stability": 0.91, "avg_drift": 0.19, "avg_risk": 0.29},
        {"timestamp": "2026-02-15T00:00:00+00:00", "weights_after": {"alpha": 1.03, "beta": 0.48, "gamma": 0.72}, "avg_stability": 0.92, "avg_drift": 0.18, "avg_risk": 0.28},
        {"timestamp": "2026-02-16T00:00:00+00:00", "weights_after": {"alpha": 1.04, "beta": 0.47, "gamma": 0.73}, "avg_stability": 0.93, "avg_drift": 0.17, "avg_risk": 0.27},
        {"timestamp": "2026-02-17T00:00:00+00:00", "weights_after": {"alpha": 1.05, "beta": 0.46, "gamma": 0.74}, "avg_stability": 0.94, "avg_drift": 0.16, "avg_risk": 0.26},
        {"timestamp": "2026-02-18T00:00:00+00:00", "weights_after": {"alpha": 1.06, "beta": 0.45, "gamma": 0.75}, "avg_stability": 0.95, "avg_drift": 0.15, "avg_risk": 0.25},
        {"timestamp": "2026-02-19T00:00:00+00:00", "weights_after": {"alpha": 1.07, "beta": 0.44, "gamma": 0.76}, "avg_stability": 0.96, "avg_drift": 0.14, "avg_risk": 0.24},
    ]
    pd_hist.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in pd_hist_rows) + "\n", encoding="utf-8")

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
        parallel_decision_history_jsonl=pd_hist,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "parallelDecisionWeightTrendChart" in html
    assert "drawParallelDecisionWeightTrendChart" in html
    assert "PD3TREND" in html
    assert "quality_stability" in html
    assert "quality_drift" in html
    assert "quality_risk" in html
    assert "1.07" in html
    assert "0.44" in html
    assert "0.76" in html
