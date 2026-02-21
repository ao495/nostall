from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_causal_credit_kpis_and_trend(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    evolution = tmp_path / "evolution_control_decision.json"
    causal_log = tmp_path / "causal_credit_log.jsonl"
    out = tmp_path / "scheduler_dashboard.html"

    status.write_text(json.dumps({"summary": {"total": 1, "success": 1, "failed": 0}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0, "retry_failed": 0}, "retry_attempts": []}), encoding="utf-8")
    plan.write_text(
        json.dumps(
            {
                "inputs": {},
                "proposed_changes": [],
                "decision_trace": {
                    "weights": {},
                    "components": {},
                    "causal_credit_estimator": {
                        "score": 0.1100,
                        "confidence": 0.9100,
                        "delta_rule_update_rate": 0.0120,
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "guard": {}}), encoding="utf-8")
    mini_trace.write_text("", encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "errors": [], "warnings": []}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0, "guard_reasons": []}), encoding="utf-8")
    evolution.write_text(json.dumps({"mode": "normal", "targets": {"alpha": 0.05, "beta": 0.03}}, ensure_ascii=False), encoding="utf-8")
    causal_log.write_text("", encoding="utf-8")

    history_rows = [
        {"date": "2026-02-18", "evolution_causal_score_latest": 0.10, "evolution_causal_confidence": 0.90, "evolution_causal_delta_rate": 0.010},
        {"date": "2026-02-19", "evolution_causal_score_latest": 0.11, "evolution_causal_confidence": 0.91, "evolution_causal_delta_rate": 0.012},
    ]
    history.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in history_rows) + "\n", encoding="utf-8")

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
        causal_credit_log_jsonl=causal_log,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "causal_credit_score_latest" in html
    assert "causal_credit_confidence" in html
    assert "delta_rule_update_rate_applied" in html
    assert "causal_estimator_trend (7d)" in html
    assert "lag(score→stability, +1d)" in html
    assert "lag(delta→drift, +1d)" in html
    assert "lag(stability→rate, +1d)" in html
    assert "causalCreditMiniTrendChart" in html
