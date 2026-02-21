from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_evolution_dashboard_reasoning_stability_fields_render(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    evolution = tmp_path / "evolution_control_decision.json"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}), encoding="utf-8")
    plan.write_text(json.dumps({"inputs": {}, "proposed_changes": []}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    mini_trace.write_text("", encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "errors": [], "warnings": []}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": True, "beta": 0.03, "guard_reasons": []}), encoding="utf-8")
    evolution.write_text(
        json.dumps(
            {
                "mode": "normal",
                "freeze": False,
                "reason": "normal_band",
                "targets": {"alpha": 0.05, "beta": 0.03},
                "signals": {
                    "reasoning_stability_latest": 0.74,
                    "reasoning_stability_avg_7d": 0.71,
                },
                "trend": {"reasoning_stability": "mid"},
                "risk_flags": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    history.write_text(
        json.dumps(
            {
                "date": "2026-02-19",
                "evolution_mode": "normal",
                "evolution_beta_target": 0.03,
                "evolution_alpha_target": 0.05,
                "evolution_reasoning_stability": "mid",
                "evolution_reasoning_stability_latest": 0.74,
                "evolution_reasoning_stability_avg_7d": 0.71,
                "evolution_freeze": False,
                "evolution_reason": "normal_band",
                "evolution_risk_flags": [],
            },
            ensure_ascii=False,
        )
        + "\n",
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
        output_html=out,
    )
    html = out.read_text(encoding="utf-8")
    assert "reasoning_stability" in html
    assert "reasoning_stability_latest" in html
    assert "reasoning_stability_avg_7d" in html
    assert "0.740" in html
    assert "0.710" in html

