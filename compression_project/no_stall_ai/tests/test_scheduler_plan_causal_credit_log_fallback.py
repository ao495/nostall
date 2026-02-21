from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def test_scheduler_plan_causal_credit_fallback_without_factors(tmp_path: Path) -> None:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    history = tmp_path / "scheduler_history.jsonl"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "scheduler_plan.json"
    causal = tmp_path / "causal_credit_log.jsonl"

    status.write_text(json.dumps({"tasks": [], "summary": {"failed": 0}}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retry_failed": 0}}), encoding="utf-8")
    zero.write_text(json.dumps({"match_rate": 0.65}), encoding="utf-8")
    longi.write_text(
        json.dumps(
            {
                "drift": {"variance": [0.12]},
                "role_ratios": {"explorer": [0.40], "stabilizer": [0.30], "evaluator": [0.30]},
                "revision": {"applied": [0], "rejected": [0], "hold": [0]},
            }
        ),
        encoding="utf-8",
    )
    history.write_text(
        json.dumps(
            {
                "date": "2026-02-19",
                "evolution_zero_drift_state": "normal",
                "evolution_reasoning_stability_latest": 0.66,
                "evolution_reasoning_stability_avg_7d": 0.68,
                "decision_trace_drift_sensor": 0.12,
                "evolution_risk_flags": [],
                "evolution_rule_update_rate": 0.5,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    weights.write_text(
        json.dumps({"weights": {"drift_variance": 0.42, "match_rate": 0.18, "role_ratio_diff": 0.12, "revision_recent": 0.16, "failure_count_recent": 0.12}, "alpha": 0.05}),
        encoding="utf-8",
    )

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        history_jsonl=history,
        zero_api_json=zero,
        longitudinal_json=longi,
        weights_state_json=weights,
        output_json=out,
        causal_credit_log_jsonl=causal,
    )

    rows = [json.loads(x) for x in causal.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(rows) == 1
    e = rows[0]
    assert e["zd_state"] == "normal"
    assert abs(float(e["rule_update_rate"]) - 0.5) < 1e-9
    assert abs(float(e["factors"]["base_rate"]) - 0.5) < 1e-9
    assert abs(float(e["factors"]["stability_factor"]) - 1.0) < 1e-9
    assert abs(float(e["factors"]["drift_factor"]) - 1.0) < 1e-9
    assert abs(float(e["factors"]["spike_factor"]) - 1.0) < 1e-9
    assert abs(float(e["factors"]["final_rate"]) - 0.5) < 1e-9

