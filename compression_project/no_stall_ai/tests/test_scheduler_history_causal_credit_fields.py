from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_history import build_scheduler_history


def test_scheduler_history_includes_causal_credit_fields(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    history = tmp_path / "scheduler_history.jsonl"

    status.write_text(json.dumps({"summary": {"failed": 0}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retried": 0, "retry_success": 0}}), encoding="utf-8")
    plan.write_text(
        json.dumps(
            {
                "proposed_changes": [],
                "decision_trace": {
                    "weighted_score": 0.1,
                    "final_shift_minutes": 0,
                    "components": {},
                    "weights": {},
                    "causal_credit_estimator": {
                        "score": 0.1234,
                        "confidence": 0.8765,
                        "delta_rule_update_rate": 0.0123,
                    },
                },
            }
        ),
        encoding="utf-8",
    )

    build_scheduler_history(
        status_json=status,
        heal_json=heal,
        plan_json=plan,
        history_jsonl=history,
        keep_days=14,
        snapshot_date="2026-02-19",
    )

    lines = [x for x in history.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert abs(float(row["evolution_causal_score_latest"]) - 0.1234) < 1e-9
    assert abs(float(row["evolution_causal_confidence"]) - 0.8765) < 1e-9
    assert abs(float(row["evolution_causal_delta_rate"]) - 0.0123) < 1e-9
