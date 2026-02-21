from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_includes_mini_feedback_trend_panel(tmp_path: Path) -> None:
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
    mini_trace.write_text("", encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "errors": [], "warnings": []}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": True, "beta": 0.03, "guard_reasons": []}), encoding="utf-8")
    history.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "date": "2026-02-18",
                        "mini_feedback_applied": False,
                        "mini_feedback_beta": 0.0,
                        "mini_feedback_guard": ["health_not_green"],
                        "mini_feedback_law_template_source": "internal",
                        "decision_trace_weighted_score": 0.2,
                        "decision_trace_final_shift_minutes": 0,
                        "decision_trace_components": {},
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "date": "2026-02-19",
                        "mini_feedback_applied": True,
                        "mini_feedback_beta": 0.03,
                        "mini_feedback_guard": [],
                        "mini_feedback_law_template_source": "external",
                        "decision_trace_weighted_score": 0.3,
                        "decision_trace_final_shift_minutes": 15,
                        "decision_trace_components": {},
                    },
                    ensure_ascii=False,
                ),
            ]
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
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Mini Feedback Trend (14 days)" in html
    assert "miniFeedbackTrendChart" in html
    assert "health_not_green" in html
    assert "count(14d)" in html
    assert "law_template_source" in html
    assert "external" in html

