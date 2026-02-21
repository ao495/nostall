from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.run_parallel_convergence_v20 import run_parallel_convergence_v20


def test_run_parallel_convergence_v20_writes_outputs_and_state(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    out = tmp_path / "convergence_trace_v01.json"
    hist = tmp_path / "convergence_trace_history_v01.jsonl"
    compare = tmp_path / "convergence_parallel_compare_v20.json"
    policy = tmp_path / "convergence_self_heal_policy_v063.json"
    drift = tmp_path / "convergence_drift_forecast_v04.json"
    state = tmp_path / "convergence_parallel_civilization_state_v20.json"
    insight = tmp_path / "convergence_parallel_civilization_insight_v21.json"
    trend = tmp_path / "convergence_parallel_civilization_insight_trend_v211.json"
    plan.write_text(json.dumps({"summary": "civilization convergence cycle"}, ensure_ascii=False), encoding="utf-8")
    policy.write_text(
        json.dumps(
            {
                "version": "v0.7",
                "recommended_policy": {
                    "depth_boost_bias": 0.6,
                    "reset_preference": 0.4,
                    "rerun_priority": 0.8,
                },
                "driver_policy": {"variance_up": {"prefer_depth_boost2": True, "prefer_reset": False}},
                "over_treatment_risk": "low",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    drift.write_text(json.dumps({"drivers": ["variance_up"]}, ensure_ascii=False), encoding="utf-8")
    insight.write_text(
        json.dumps(
            {
                "version": "v2.1",
                "status": "watch",
                "flags": ["over_specialized"],
                "metrics": {
                    "diversity_ratio": 0.40,
                    "depth_heavy_ratio": 0.85,
                    "reset_heavy_ratio": 0.80,
                    "conservative_ratio": 0.30,
                    "dominance_gap": 0.20,
                    "selection_concentration": 0.55,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    trend.write_text(
        json.dumps(
            {
                "version": "v2.1.2",
                "collapse_risk": 0.72,
                "trend_flags": ["risk_up", "stability_down"],
                "trend_adjustments": {
                    "mode": "safe",
                    "depth_limit": 1,
                    "reset_boost": 0.65,
                    "branch_bias": "conservative",
                },
                "slopes_7d": {
                    "diversity_risk": 0.04,
                    "bias_risk": 0.02,
                    "pressure_risk": 0.01,
                    "overall_stability": -0.05,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = run_parallel_convergence_v20(
        plan_json=plan,
        output_json=out,
        history_jsonl=hist,
        compare_json=compare,
        self_heal_policy_json=policy,
        drift_forecast_json=drift,
        civilization_state_json=state,
        civilization_insight_json=insight,
        civilization_insight_trend_json=trend,
        branches=10,
        survivors=4,
    )

    assert isinstance(result, dict)
    assert out.exists()
    assert hist.exists()
    assert compare.exists()
    assert state.exists()

    trace_payload = json.loads(out.read_text(encoding="utf-8"))
    assert trace_payload.get("mode") == "converge_v20_civilization_selected"
    assert int(trace_payload.get("parallel", {}).get("branches", 0)) == 10
    assert int(trace_payload.get("parallel", {}).get("survivors", 0)) == 4

    compare_payload = json.loads(compare.read_text(encoding="utf-8"))
    assert compare_payload.get("version") == "v2.0"
    civ = compare_payload.get("civilization", {})
    assert int(civ.get("population_size", 0)) == 10
    survivor_ids = civ.get("survivor_ids", [])
    assert isinstance(survivor_ids, list)
    assert len(survivor_ids) == 4
    branches_payload = compare_payload.get("branches", [])
    assert isinstance(branches_payload, list)
    assert branches_payload
    assert "civilization_net" in branches_payload[0].get("score_breakdown", {})
    assert "civilization_trend_net" in branches_payload[0].get("score_breakdown", {})
    assert "civilization_insight_trend_path" in compare_payload.get("policy_context", {})

    state_payload = json.loads(state.read_text(encoding="utf-8"))
    assert state_payload.get("version") == "v2.0"
    assert int(state_payload.get("generation", 0)) >= 1
    branches = state_payload.get("branches", {})
    assert isinstance(branches, dict)
    assert len(branches) == 10

    lines = [ln for ln in hist.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    hist_row = json.loads(lines[0])
    assert "stability_score" in hist_row
