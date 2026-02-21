from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_history import build_scheduler_history


def test_scheduler_history_contains_causal_evolution_7d_fields(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    mini_health = tmp_path / "mini_trace_health.json"
    evolution = tmp_path / "evolution_control_decision.json"
    causal_ev = tmp_path / "causal_evolution_log.jsonl"
    history = tmp_path / "scheduler_history.jsonl"

    status.write_text(json.dumps({"summary": {"failed": 0}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0}}), encoding="utf-8")
    plan.write_text(json.dumps({"decision_trace": {"weighted_score": 0.2, "final_shift_minutes": 0}}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "decision": "proposal_only"}), encoding="utf-8")
    mini_feedback.write_text(json.dumps({"applied": False, "beta": 0.0}, ensure_ascii=False), encoding="utf-8")
    mini_health.write_text(json.dumps({"ok": True, "warnings": [], "errors": []}, ensure_ascii=False), encoding="utf-8")
    evolution.write_text(
        json.dumps(
            {
                "mode": "normal",
                "targets": {"alpha": 0.05, "beta": 0.03, "rule_update_rate": 1.0},
                "signals": {"causal_speed_factor": 1.02, "causal_evolution_bias": 0.12},
                "trend": {"law_dependency": "mixed", "reasoning_stability": "mid", "zero_drift_state": "normal"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    causal_rows = [
        {
            "timestamp": "2026-02-18T10:00:00+00:00",
            "causal_evolution_bias": 0.10,
            "causal_speed_factor": 1.03,
            "causal_vector": {"score_stability": 0.11, "delta_drift": -0.04, "stability_rate": 0.06},
        },
        {
            "timestamp": "2026-02-19T10:00:00+00:00",
            "causal_evolution_bias": 0.20,
            "causal_speed_factor": 1.05,
            "causal_vector": {"score_stability": 0.21, "delta_drift": -0.02, "stability_rate": 0.09},
        },
    ]
    causal_ev.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in causal_rows) + "\n", encoding="utf-8")

    build_scheduler_history(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        apply_json=apply_json,
        mini_feedback_json=mini_feedback,
        mini_trace_health_json=mini_health,
        evolution_control_json=evolution,
        causal_evolution_log_jsonl=causal_ev,
        history_jsonl=history,
        keep_days=14,
        snapshot_date="2026-02-19",
    )

    rows = [json.loads(x) for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    r = rows[0]
    assert "evolution_causal_bias_7d" in r
    assert "evolution_causal_speed_7d" in r
    assert "evolution_vector_score_stability_7d" in r
    assert "evolution_vector_delta_drift_7d" in r
    assert "evolution_vector_stability_rate_7d" in r

