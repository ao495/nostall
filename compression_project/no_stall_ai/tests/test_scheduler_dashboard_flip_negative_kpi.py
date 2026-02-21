from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_flip_negative_kpi(tmp_path: Path) -> None:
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

    status.write_text(
        json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}),
        encoding="utf-8",
    )
    heal.write_text(
        json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}),
        encoding="utf-8",
    )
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
                "targets": {"alpha": 0.04, "beta": 0.02},
                "signals": {
                    "flip_negative_count_7d": 3,
                    "flip_negative_ratio_7d": 3.0 / 7.0,
                    "causal_flip_slowdown_level": 1,
                },
            }
        ),
        encoding="utf-8",
    )

    rows = [
        {"date": "2026-02-13", "evolution_causal_bias_flip": "none", "evolution_causal_flip_slowdown_applied": False},
        {"date": "2026-02-14", "evolution_causal_bias_flip": "positive_to_negative", "evolution_causal_flip_slowdown_applied": True},
        {"date": "2026-02-15", "evolution_causal_bias_flip": "none", "evolution_causal_flip_slowdown_applied": False},
        {"date": "2026-02-16", "evolution_causal_bias_flip": "positive_to_negative", "evolution_causal_flip_slowdown_applied": True},
        {"date": "2026-02-17", "evolution_causal_bias_flip": "none", "evolution_causal_flip_slowdown_applied": False},
        {"date": "2026-02-18", "evolution_causal_bias_flip": "none", "evolution_causal_flip_slowdown_applied": False},
        {"date": "2026-02-19", "evolution_causal_bias_flip": "positive_to_negative", "evolution_causal_flip_slowdown_applied": True},
    ]
    history.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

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
    assert "flip_negative_count_7d" in html
    assert "flip_negative_ratio_7d" in html
    assert "0.429" in html  # 3/7
    assert "causal_bias_flip" in html
    assert "slowdown_applied" in html
