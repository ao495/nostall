from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import build_scheduler_dashboard


def test_scheduler_dashboard_includes_evolution_control_panel(tmp_path: Path) -> None:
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
                "mode": "boost",
                "freeze": False,
                "reason": "stable_boost",
                "targets": {"alpha": 0.06, "beta": 0.08},
                "signals": {
                    "law_template_source_latest": "external",
                    "law_template_external_ratio_today": 0.72,
                    "law_template_external_ratio_7d_avg": 0.55,
                    "law_template_external_ratio_14d_avg": 0.48,
                    "causal_rate_factor": 1.07,
                    "causal_rate_reason": "causal_positive",
                    "causal_speed_factor": 1.03,
                    "causal_speed_reason": "causal_evolution_applied",
                    "causal_evolution_bias": 0.21,
                    "causal_vector": {
                        "score_stability": 0.19,
                        "delta_drift": -0.08,
                        "stability_rate": 0.12,
                    },
                    "causal_bias_run_length": -3,
                    "causal_bias_flip": "positive_to_negative",
                    "causal_speed_drop_streak": 2,
                    "causal_vector_inversion_count": 2,
                    "causal_flip_slowdown_applied": True,
                    "evolution_speed_reason_flip_level": "flip_freq_lv1",
                    "lag_score_stability": 0.23,
                    "lag_delta_drift": -0.11,
                    "lag_stability_rate": 0.17,
                    "causal_effect_score_stability": 0.19,
                    "causal_effect_delta_drift": -0.08,
                    "causal_effect_stability_rate": 0.12,
                    "causal_confidence_latest": 0.84,
                    "causal_confidence_avg_7d": 0.79,
                },
                "trend": {"law_dependency": "mixed"},
                "risk_flags": ["law_template_external_spike", "causal_bias_negative_run", "causal_speed_drop"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    history.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "date": "2026-02-18",
                        "mini_feedback_applied": True,
                        "mini_feedback_beta": 0.03,
                        "mini_feedback_guard": [],
                        "decision_trace_weighted_score": 0.2,
                        "decision_trace_final_shift_minutes": 0,
                        "decision_trace_components": {},
                        "evolution_mode": "normal",
                        "evolution_beta_target": 0.03,
                        "evolution_alpha_target": 0.05,
                        "evolution_freeze": False,
                        "evolution_reason": "normal_band",
                        "evolution_law_dependency": "internal-stable",
                        "evolution_law_template_external_ratio_7d_avg": 0.12,
                        "evolution_law_template_external_ratio_14d_avg": 0.10,
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "date": "2026-02-19",
                        "mini_feedback_applied": True,
                        "mini_feedback_beta": 0.05,
                        "mini_feedback_guard": [],
                        "decision_trace_weighted_score": 0.3,
                        "decision_trace_final_shift_minutes": -15,
                        "decision_trace_components": {},
                        "evolution_mode": "boost",
                        "evolution_beta_target": 0.08,
                        "evolution_alpha_target": 0.06,
                        "evolution_freeze": False,
                        "evolution_reason": "stable_boost",
                        "evolution_law_dependency": "mixed",
                        "evolution_law_template_external_ratio_7d_avg": 0.55,
                        "evolution_law_template_external_ratio_14d_avg": 0.48,
                        "evolution_law_template_external_spike": True,
                        "evolution_risk_flags": ["law_template_external_spike"],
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
        evolution_control_json=evolution,
        output_html=out,
    )

    html = out.read_text(encoding="utf-8")
    assert "Evolution Control (v2.0)" in html
    assert "evolutionControlChart" in html
    assert "stable_boost" in html
    assert "law_dependency" in html
    assert "external_ratio_7d" in html
    assert "law_template_external_spike" in html
    assert "causal_rate_factor" in html
    assert "causal_rate_reason" in html
    assert "causal_speed_factor" in html
    assert "causal_speed_reason" in html
    assert "causal_evolution_bias" in html
    assert "Causal Evolution Map (7d)" in html
    assert "causal_bias_avg_7d" in html
    assert "causal_bias_run_length" in html
    assert "causal_bias_flip" in html
    assert "flip_negative_count_7d" in html
    assert "flip_negative_ratio_7d" in html
    assert "flip_negative_level_7d" in html
    assert "evolution_speed_reason_flip_level" in html
    assert "causal_speed_drop_streak" in html
    assert "causal_vector_inversion_count" in html
    assert "flip_slowdown_applied" in html
    assert "causal_bias_negative_run" in html
    assert "causal_speed_drop" in html
    assert "causal_flip_negative_high_frequency" in html
    assert "lag_score→stability" in html
    assert "lag_delta→drift" in html
    assert "lag_stability→rate" in html
    assert "slowdown_applied" in html
