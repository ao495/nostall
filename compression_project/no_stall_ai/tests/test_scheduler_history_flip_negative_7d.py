from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_history import build_scheduler_history


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_scheduler_history_flip_negative_count_7d(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    plan = tmp_path / "scheduler_plan.json"
    apply_json = tmp_path / "scheduler_apply_result.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    mini_health = tmp_path / "mini_trace_health.json"
    evolution = tmp_path / "evolution_control_decision.json"
    history = tmp_path / "scheduler_history.jsonl"

    _write_json(status, {"summary": {"failed": 0}})
    _write_json(heal, {"summary": {"retried": 0, "retry_success": 0}})
    _write_json(plan, {"decision_trace": {"components": {}, "weights": {}}})
    _write_json(apply_json, {"summary": {"applied_count": 0}, "decision": "proposal_only"})
    _write_json(mini_feedback, {"applied": False, "beta": 0.0, "guard_reasons": []})
    _write_json(mini_health, {"ok": True, "warnings": [], "errors": []})
    _write_json(
        evolution,
        {
            "signals": {"causal_bias_flip": "positive_to_negative"},
            "risk_flags": ["causal_bias_flip_negative"],
        },
    )

    history_rows = [
        {"date": "2026-02-13", "evolution_causal_bias_flip": "none"},
        {"date": "2026-02-14", "evolution_causal_bias_flip": "positive_to_negative"},
        {"date": "2026-02-15", "evolution_causal_bias_flip": "none"},
        {"date": "2026-02-16", "evolution_causal_bias_flip": "positive_to_negative"},
        {"date": "2026-02-17", "evolution_causal_bias_flip": "none"},
        {"date": "2026-02-18", "evolution_causal_bias_flip": "none"},
    ]
    history.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in history_rows) + "\n", encoding="utf-8")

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
    latest = rows[-1]
    # 2026-02-13..19 の7日窓で flip-negative は 14,16,19 の3回
    assert int(latest["evolution_flip_negative_count_7d"]) == 3
    assert abs(float(latest["evolution_flip_negative_ratio_7d"]) - (3.0 / 7.0)) < 1e-6
