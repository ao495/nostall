from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_evolution_speed_render(tmp_path: Path) -> None:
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
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0, "guard_reasons": []}), encoding="utf-8")
    evolution.write_text(
        json.dumps(
            {
                "mode": "slowdown",
                "evolution_speed": "slowdown",
                "evolution_speed_reason": "zero_drift_degraded",
                "targets": {"alpha": 0.03, "beta": 0.0, "rule_update_rate": 0.5},
                "signals": {
                    "reasoning_stability_latest": 0.52,
                    "reasoning_stability_avg_7d": 0.58,
                    "rule_update_rate_reason": "slowdown",
                },
                "trend": {"reasoning_stability": "low", "law_dependency": "mixed"},
                "risk_flags": ["reasoning_instability", "zero_drift_degraded"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    history.write_text(
        json.dumps(
            {
                "date": "2026-02-19",
                "evolution_mode": "slowdown",
                "evolution_speed": "slowdown",
                "evolution_speed_reason": "zero_drift_degraded",
                "evolution_beta_target": 0.0,
                "evolution_alpha_target": 0.03,
                "evolution_rule_update_rate": 0.5,
                "evolution_rule_update_rate_reason": "slowdown",
                "evolution_reasoning_stability": "low",
                "evolution_reasoning_stability_latest": 0.52,
                "evolution_reasoning_stability_avg_7d": 0.58,
                "evolution_reasoning_instability": True,
                "evolution_risk_flags": ["reasoning_instability", "zero_drift_degraded"],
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
    assert "evolution_speed" in html
    assert "evolution_speed_reason" in html
    assert "rule_update_rate" in html
    assert "rule_update_rate_reason" in html
    assert "zero_drift_degraded" in html
