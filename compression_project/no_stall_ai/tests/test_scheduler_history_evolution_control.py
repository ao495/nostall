from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_history import build_scheduler_history


def test_scheduler_history_contains_evolution_fields(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    mini_health = tmp_path / "mini_trace_health.json"
    evolution = tmp_path / "evolution_control_decision.json"
    history = tmp_path / "scheduler_history.jsonl"

    status.write_text(json.dumps({"summary": {"failed": 0}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0}}), encoding="utf-8")
    plan.write_text(json.dumps({"decision_trace": {"weighted_score": 0.2, "final_shift_minutes": 15, "components": {}, "weights": {}}}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "decision": "proposal_only"}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0, "guard_reasons": ["x"]}, ensure_ascii=False), encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "warnings": [], "errors": []}, ensure_ascii=False), encoding="utf-8")
    evolution.write_text(
        json.dumps(
            {
                "mode": "boost",
                "evolution_speed": "normal",
                "evolution_speed_reason": "boost_allowed",
                "freeze": False,
                "reason": "stable_boost",
                "targets": {"alpha": 0.06, "beta": 0.08, "rule_update_rate": 1.0},
                "risk_flags": ["law_template_external_spike"],
                "signals": {
                    "law_template_source_latest": "external",
                    "law_template_external_ratio_today": 0.7,
                    "law_template_external_ratio_7d_avg": 0.5,
                    "law_template_external_ratio_14d_avg": 0.4,
                    "rule_update_rate_reason": "normal_speed",
                    "rule_update_rate_factors": {
                        "base_rate": 1.0,
                        "stability_factor": 0.92,
                        "drift_factor": 0.88,
                        "spike_factor": 1.0,
                        "final_rate": 0.8096,
                    },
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
                    "causal_confidence_avg_7d": 0.79,
                    "causal_effect_score_stability": 0.19,
                    "causal_effect_delta_drift": -0.08,
                    "causal_effect_stability_rate": 0.12,
                },
                "trend": {"law_dependency": "mixed"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    build_scheduler_history(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        mini_feedback_json=mini_feedback,
        mini_trace_health_json=mini_health,
        evolution_control_json=evolution,
        history_jsonl=history,
        keep_days=14,
        snapshot_date="2026-02-19",
    )

    rows = [json.loads(x) for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    r = rows[0]
    assert r["mini_health_class"] == "green"
    assert r["evolution_mode"] == "boost"
    assert abs(float(r["evolution_beta_target"]) - 0.08) < 1e-9
    assert abs(float(r["evolution_alpha_target"]) - 0.06) < 1e-9
    assert r["evolution_speed"] == "normal"
    assert r["evolution_speed_reason"] == "boost_allowed"
    assert r["evolution_speed_reason_flip_level"] == "flip_freq_lv1"
    assert abs(float(r["evolution_rule_update_rate"]) - 1.0) < 1e-9
    assert r["evolution_rule_update_rate_reason"] == "normal_speed"
    assert isinstance(r["evolution_rule_update_rate_factors"], dict)
    assert abs(float(r["evolution_rule_update_rate_factors"]["base_rate"]) - 1.0) < 1e-9
    assert r["evolution_law_dependency"] == "mixed"
    assert r["evolution_law_template_source_latest"] == "external"
    assert abs(float(r["evolution_law_template_external_ratio_7d_avg"]) - 0.5) < 1e-9
    assert bool(r["evolution_law_template_external_spike"]) is True
    assert abs(float(r["evolution_causal_rate_factor"]) - 1.07) < 1e-9
    assert r["evolution_causal_rate_reason"] == "causal_positive"
    assert abs(float(r["evolution_causal_speed_factor"]) - 1.03) < 1e-9
    assert r["evolution_causal_speed_reason"] == "causal_evolution_applied"
    assert abs(float(r["evolution_causal_evolution_bias"]) - 0.21) < 1e-9
    assert isinstance(r["evolution_causal_vector"], dict)
    assert int(r["evolution_causal_bias_run_length"]) == -3
    assert r["evolution_causal_bias_flip"] == "positive_to_negative"
    assert int(r["evolution_causal_speed_drop_streak"]) == 2
    assert int(r["evolution_causal_vector_inversion_count"]) == 2
    assert bool(r["evolution_causal_flip_slowdown_applied"]) is True
    assert "evolution_flip_negative_count_7d" in r
    assert "evolution_flip_negative_ratio_7d" in r
    assert "evolution_flip_negative_level_7d" in r
    assert abs(float(r["evolution_lag_score_stability"]) - 0.23) < 1e-9
    assert abs(float(r["evolution_lag_delta_drift"]) + 0.11) < 1e-9
    assert abs(float(r["evolution_lag_stability_rate"]) - 0.17) < 1e-9
    assert abs(float(r["evolution_causal_confidence_avg_7d"]) - 0.79) < 1e-9
