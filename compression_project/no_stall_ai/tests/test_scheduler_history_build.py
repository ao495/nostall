from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_history import build_scheduler_history


def test_scheduler_history_keeps_last_7_and_replaces_same_day(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    history = tmp_path / "scheduler_history.jsonl"

    status.write_text(json.dumps({"summary": {"failed": 2}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 1, "retry_success": 1}}), encoding="utf-8")
    plan.write_text(
        json.dumps(
            {
                "proposed_changes": [{"shift_minutes": -15}, {"shift_minutes": 15}],
                "decision_trace": {
                    "weights": {
                        "drift_variance": 0.42,
                        "match_rate": 0.18,
                        "role_ratio_diff": 0.12,
                        "revision_recent": 0.16,
                        "failure_count_recent": 0.12,
                    },
                    "weight_update": {
                        "applied": True,
                        "reason": "history_success_alignment",
                        "alpha_old": 0.05,
                        "alpha_new": 0.055,
                        "alpha_reason": "stable_low_drift_low_delta",
                        "old": {
                            "drift_variance": 0.42,
                            "match_rate": 0.18,
                            "role_ratio_diff": 0.12,
                            "revision_recent": 0.16,
                            "failure_count_recent": 0.12,
                        },
                        "new": {
                            "drift_variance": 0.40,
                            "match_rate": 0.19,
                            "role_ratio_diff": 0.12,
                            "revision_recent": 0.17,
                            "failure_count_recent": 0.12,
                        },
                    },
                    "weighted_score": 0.25,
                    "final_shift_minutes": 15,
                    "reason": "drift_variance_high",
                    "drift_sensor_score": 0.42,
                    "variance_sensor_score": 0.18,
                    "contradiction_sensor_score": 0.07,
                    "components": {"drift_variance": 1.2, "match_rate": 0.3},
                },
            }
        ),
        encoding="utf-8",
    )

    # 8日分投入して7日保持を確認
    for i in range(8):
        day = f"2026-02-{i+1:02d}"
        build_scheduler_history(
            status_json=status,
            heal_json=heal,
            plan_json=plan,
            history_jsonl=history,
            keep_days=7,
            snapshot_date=day,
        )

    lines = [x for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines) == 7
    first = json.loads(lines[0])
    last = json.loads(lines[-1])
    assert first["date"] == "2026-02-02"
    assert last["date"] == "2026-02-08"
    assert "decision_trace_weighted_score" in last
    assert "decision_trace_weights" in last
    assert "decision_trace_weight_update" in last
    assert "decision_trace_weight_delta" in last
    assert last["decision_trace_alpha_old"] == 0.05
    assert last["decision_trace_alpha_new"] == 0.055
    assert last["decision_trace_alpha_reason"] == "stable_low_drift_low_delta"
    assert "decision_trace_components" in last
    assert last["decision_trace_drift_sensor"] == 0.42
    assert last["decision_trace_variance_sensor"] == 0.18
    assert last["decision_trace_contradiction_sensor"] == 0.07
    assert last["decision_trace_weight_delta"]["drift_variance"] == -0.02

    # 同日再投入で置換（行数不変）
    status.write_text(json.dumps({"summary": {"failed": 9}}), encoding="utf-8")
    build_scheduler_history(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        history_jsonl=history,
        keep_days=7,
        snapshot_date="2026-02-08",
    )
    lines2 = [x for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines2) == 7
    last2 = json.loads(lines2[-1])
    assert last2["date"] == "2026-02-08"
    assert last2["failure_count"] == 9
