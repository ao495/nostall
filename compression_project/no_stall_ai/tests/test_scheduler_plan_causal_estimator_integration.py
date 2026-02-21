from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_scheduler_plan_applies_causal_estimator_delta(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    causal = tmp_path / "causal_credit_log.jsonl"
    out = tmp_path / "scheduler_plan.json"

    _write(status, {"summary": {"failed": 0}, "tasks": []})
    _write(heal, {"summary": {"retry_failed": 0}})
    _write(zero, {"match_rate": 0.8})
    _write(
        longi,
        {
            "drift": {"variance": [0.05]},
            "role_ratios": {"explorer": [0.34], "stabilizer": [0.33], "evaluator": [0.33]},
            "revision": {"applied": [0], "rejected": [0], "hold": [0]},
        },
    )

    # history provides base rule_update_rate=0.50
    history.write_text(
        json.dumps(
            {
                "date": "2026-02-19",
                "evolution_rule_update_rate": 0.50,
                "evolution_rule_update_rate_reason": "normal_speed",
                "evolution_reasoning_stability": "mid",
                "evolution_risk_flags": [],
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    # 30 rows with positive credit tendency -> positive delta
    rows = []
    for _ in range(30):
        rows.append(
            json.dumps(
                {
                    "credit": {"stability": 0.20, "drift": -0.05, "spike": -0.02, "external": 0.00},
                },
                ensure_ascii=False,
            )
        )
    causal.write_text("\n".join(rows) + "\n", encoding="utf-8")

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        history_jsonl=history,
        zero_api_json=zero,
        longitudinal_json=longi,
        output_json=out,
        causal_credit_log_jsonl=causal,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))

    assert float(payload["rule_update_rate"]) > 0.50
    assert "causal_estimator(" in str(payload["rule_update_rate_reason"])
    est = payload.get("decision_trace", {}).get("causal_credit_estimator", {})
    assert bool(est.get("applied", False)) is True
    assert float(est.get("delta_rule_update_rate", 0.0)) > 0.0
