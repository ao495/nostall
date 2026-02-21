from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_history import build_scheduler_history


def test_scheduler_history_contains_mini_feedback_fields(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    history = tmp_path / "scheduler_history.jsonl"

    status.write_text(json.dumps({"summary": {"failed": 0}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0}}), encoding="utf-8")
    plan.write_text(json.dumps({"decision_trace": {"weighted_score": 0.1, "final_shift_minutes": 0, "components": {}, "weights": {}}}), encoding="utf-8")
    apply_json.write_text(json.dumps({"summary": {"applied_count": 0}, "decision": "proposal_only"}), encoding="utf-8")
    mini_feedback.write_text(
        json.dumps(
            {
                "applied": True,
                "beta": 0.03,
                "guard_reasons": [],
                "mini_success_components": {"match_rate": 0.7},
                "weight_update": {"delta": {"match_rate": 0.01}},
                "law_template_source_summary": {
                    "latest_source": "external",
                    "external_ratio": 0.8,
                    "counts": {"internal": 1, "external": 4},
                },
                "sensor_stability": {"latest": 0.84, "avg_7d": 0.79, "min": 0.55, "max": 0.92, "count": 20},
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
        history_jsonl=history,
        keep_days=14,
        snapshot_date="2026-02-19",
    )

    rows = [json.loads(x) for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    r = rows[0]
    assert r["mini_feedback_applied"] is True
    assert abs(float(r["mini_feedback_beta"]) - 0.03) < 1e-9
    assert "mini_feedback_delta" in r
    assert "mini_feedback_success_components" in r
    assert r["mini_feedback_law_template_source"] == "external"
    assert abs(float(r["mini_feedback_law_template_external_ratio"]) - 0.8) < 1e-9
    assert r["mini_feedback_law_template_counts"]["external"] == 4
    assert abs(float(r["mini_feedback_sensor_stability_latest"]) - 0.84) < 1e-9
    assert abs(float(r["mini_feedback_sensor_stability_avg_7d"]) - 0.79) < 1e-9

