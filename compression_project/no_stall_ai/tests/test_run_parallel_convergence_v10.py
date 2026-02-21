from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.run_parallel_convergence_v10 import run_parallel_convergence_v10


def test_run_parallel_convergence_v10_writes_outputs(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    out = tmp_path / "convergence_trace_v01.json"
    hist = tmp_path / "convergence_trace_history_v01.jsonl"
    compare = tmp_path / "convergence_parallel_compare_v10.json"
    state = tmp_path / "convergence_parallel_branch_state_v13.json"
    plan.write_text(
        json.dumps(
            {
                "summary": "parallel convergence cycle",
                "decision_trace": {"reason": "parallel-test"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = run_parallel_convergence_v10(
        plan_json=plan,
        output_json=out,
        history_jsonl=hist,
        compare_json=compare,
        branch_state_json=state,
        branches=3,
    )

    assert isinstance(result, dict)
    assert out.exists()
    assert compare.exists()
    assert hist.exists()
    assert state.exists()

    trace_payload = json.loads(out.read_text(encoding="utf-8"))
    assert trace_payload.get("mode") == "converge_v01_parallel_selected"
    assert isinstance(trace_payload.get("iterations"), list)
    assert trace_payload.get("iterations_count", 0) >= 1
    assert int(trace_payload.get("parallel", {}).get("selected_branch", 0)) >= 1

    compare_payload = json.loads(compare.read_text(encoding="utf-8"))
    branches = compare_payload.get("branches")
    assert isinstance(branches, list)
    assert len(branches) == 3
    assert int(compare_payload.get("selected_branch", 0)) >= 1
    assert isinstance(compare_payload.get("policy_context"), dict)
    assert compare_payload.get("version") == "v1.4"

    lines = [ln for ln in hist.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1
    hist_entry = json.loads(lines[0])
    assert "stability_score" in hist_entry
    assert "final_quality_score" in hist_entry

    state_payload = json.loads(state.read_text(encoding="utf-8"))
    selected_branch = int(compare_payload.get("selected_branch", 0))
    selected_row = state_payload.get("branches", {}).get(str(selected_branch), {})
    assert int(selected_row.get("selected", 0)) >= 1
    assert int(selected_row.get("runs", 0)) >= 1


def test_run_parallel_convergence_v10_policy_can_shift_selection(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    out = tmp_path / "convergence_trace_v01.json"
    hist = tmp_path / "convergence_trace_history_v01.jsonl"
    compare = tmp_path / "convergence_parallel_compare_v10.json"
    state = tmp_path / "convergence_parallel_branch_state_v13.json"
    policy = tmp_path / "convergence_self_heal_policy_v063.json"
    drift = tmp_path / "convergence_drift_forecast_v04.json"
    plan.write_text(json.dumps({"summary": "policy-aware convergence"}, ensure_ascii=False), encoding="utf-8")
    policy.write_text(
        json.dumps(
            {
                "version": "v0.7",
                "over_treatment_risk": "low",
                "recommended_policy": {
                    "depth_boost_bias": 1.0,
                    "reset_preference": 0.0,
                    "rerun_priority": 1.0,
                },
                "driver_policy": {
                    "variance_up": {"prefer_depth_boost2": True, "prefer_reset": False},
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    drift.write_text(
        json.dumps({"drivers": ["variance_up"]}, ensure_ascii=False),
        encoding="utf-8",
    )

    result = run_parallel_convergence_v10(
        plan_json=plan,
        output_json=out,
        history_jsonl=hist,
        compare_json=compare,
        self_heal_policy_json=policy,
        drift_forecast_json=drift,
        branch_state_json=state,
        branches=3,
    )

    # depth重視policyにより branch-1(depth_recover) が優先されることを確認
    assert int(result.get("selected_branch", 0)) == 1

    compare_payload = json.loads(compare.read_text(encoding="utf-8"))
    assert compare_payload.get("policy_context", {}).get("active_drivers") == ["variance_up"]
    branch_rows = compare_payload.get("branches", [])
    assert isinstance(branch_rows, list)
    first = next((r for r in branch_rows if int(r.get("branch", 0)) == 1), {})
    assert _has_positive_policy_net(first)


def test_run_parallel_convergence_v10_state_can_shift_selection(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    out = tmp_path / "convergence_trace_v01.json"
    hist = tmp_path / "convergence_trace_history_v01.jsonl"
    compare = tmp_path / "convergence_parallel_compare_v10.json"
    state = tmp_path / "convergence_parallel_branch_state_v13.json"
    plan.write_text(json.dumps({"summary": "state-biased convergence"}, ensure_ascii=False), encoding="utf-8")
    state.write_text(
        json.dumps(
            {
                "version": "v1.4",
                "branches": {
                    "1": {"weight": 0.98, "runs": 10, "selected": 8, "avg_score": 0.72},
                    "2": {"weight": 0.45, "runs": 10, "selected": 1, "avg_score": 0.68},
                    "3": {"weight": 0.08, "runs": 10, "selected": 1, "avg_score": 0.64},
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = run_parallel_convergence_v10(
        plan_json=plan,
        output_json=out,
        history_jsonl=hist,
        compare_json=compare,
        branch_state_json=state,
        branches=3,
    )

    assert int(result.get("selected_branch", 0)) == 1
    compare_payload = json.loads(compare.read_text(encoding="utf-8"))
    b1 = next((r for r in compare_payload.get("branches", []) if int(r.get("branch", 0)) == 1), {})
    assert _has_positive_evolution_net(b1)


def test_run_parallel_convergence_v10_driver_affinity_can_shift_selection(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    out = tmp_path / "convergence_trace_v01.json"
    hist = tmp_path / "convergence_trace_history_v01.jsonl"
    compare = tmp_path / "convergence_parallel_compare_v10.json"
    state = tmp_path / "convergence_parallel_branch_state_v13.json"
    drift = tmp_path / "convergence_drift_forecast_v04.json"
    plan.write_text(json.dumps({"summary": "driver-affinity convergence"}, ensure_ascii=False), encoding="utf-8")
    drift.write_text(json.dumps({"drivers": ["variance_up"]}, ensure_ascii=False), encoding="utf-8")
    state.write_text(
        json.dumps(
            {
                "version": "v1.4",
                "branches": {
                    "1": {"weight": 0.50, "runs": 6, "selected": 2, "avg_score": 0.70},
                    "2": {"weight": 0.50, "runs": 6, "selected": 2, "avg_score": 0.70},
                    "3": {"weight": 0.50, "runs": 6, "selected": 2, "avg_score": 0.70},
                },
                "driver_affinity": {
                    "variance_up": {
                        "1": {"weight": 0.10, "hits": 6, "success": 0},
                        "2": {"weight": 0.10, "hits": 6, "success": 0},
                        "3": {"weight": 0.95, "hits": 6, "success": 5},
                    }
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = run_parallel_convergence_v10(
        plan_json=plan,
        output_json=out,
        history_jsonl=hist,
        compare_json=compare,
        branch_state_json=state,
        drift_forecast_json=drift,
        branches=3,
    )

    assert int(result.get("selected_branch", 0)) == 3
    compare_payload = json.loads(compare.read_text(encoding="utf-8"))
    b3 = next((r for r in compare_payload.get("branches", []) if int(r.get("branch", 0)) == 3), {})
    assert _has_positive_driver_affinity_net(b3)


def _has_positive_policy_net(row: dict) -> bool:
    breakdown = row.get("score_breakdown", {}) if isinstance(row.get("score_breakdown"), dict) else {}
    try:
        return float(breakdown.get("policy_net", 0.0)) > 0.0
    except (TypeError, ValueError):
        return False


def _has_positive_evolution_net(row: dict) -> bool:
    breakdown = row.get("score_breakdown", {}) if isinstance(row.get("score_breakdown"), dict) else {}
    try:
        return float(breakdown.get("evolution_net", 0.0)) > 0.0
    except (TypeError, ValueError):
        return False


def _has_positive_driver_affinity_net(row: dict) -> bool:
    breakdown = row.get("score_breakdown", {}) if isinstance(row.get("score_breakdown"), dict) else {}
    try:
        return float(breakdown.get("driver_affinity_net", 0.0)) > 0.0
    except (TypeError, ValueError):
        return False
