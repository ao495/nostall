from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_convergence_self_heal_v06 import (
    build_convergence_self_heal_v06,
    evaluate_convergence_self_heal_v06,
)


def test_convergence_self_heal_v06_triggered() -> None:
    drift_forecast = {"likelihood": 0.82, "level": "High"}
    anomaly = {"status": "Critical", "instant_drop": True}
    history = [
        {"likelihood": 0.45},
        {"likelihood": 0.58},
        {"likelihood": 0.72},
    ]
    payload = evaluate_convergence_self_heal_v06(drift_forecast, anomaly, history, window_days=7)
    assert payload.get("triggered") is True
    assert payload.get("action") == "hard_reconverge"
    assert payload.get("severity") == "high"
    actions = payload.get("actions", {})
    assert actions.get("rerun_converge_v01") is True
    assert int(actions.get("heal_depth_boost", 0)) >= 1


def test_convergence_self_heal_v06_not_triggered(tmp_path: Path) -> None:
    drift_forecast = tmp_path / "drift.json"
    anomaly = tmp_path / "anomaly.json"
    history = tmp_path / "drift_history.jsonl"
    out = tmp_path / "self_heal.json"

    drift_forecast.write_text(json.dumps({"likelihood": 0.12, "level": "Low"}), encoding="utf-8")
    anomaly.write_text(json.dumps({"status": "OK"}), encoding="utf-8")
    history.write_text(
        "\n".join(
            [
                json.dumps({"timestamp": "2026-02-20T00:00:00+00:00", "likelihood": 0.10}),
                json.dumps({"timestamp": "2026-02-21T00:00:00+00:00", "likelihood": 0.12}),
                json.dumps({"timestamp": "2026-02-22T00:00:00+00:00", "likelihood": 0.11}),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    build_convergence_self_heal_v06(
        drift_forecast_json=drift_forecast,
        drift_history_jsonl=history,
        anomaly_json=anomaly,
        output_json=out,
        window_days=7,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload.get("triggered") is False
    assert payload.get("action") == "none"
    assert payload.get("severity") == "none"


def test_convergence_self_heal_v06_policy_bias_applied() -> None:
    drift_forecast = {"likelihood": 0.60, "level": "Medium"}
    anomaly = {"status": "Warning"}
    history = [
        {"likelihood": 0.30},
        {"likelihood": 0.45},
        {"likelihood": 0.60},
    ]
    policy = {
        "recommended_policy": {
            "depth_boost_bias": 0.9,
            "reset_preference": 0.85,
            "rerun_priority": 0.9,
        }
    }
    payload = evaluate_convergence_self_heal_v06(drift_forecast, anomaly, history, policy, window_days=7)
    actions = payload.get("actions", {})
    assert payload.get("triggered") is True
    assert int(actions.get("heal_depth_boost", 0)) >= 2
    assert bool(actions.get("reset_filter_weights", False)) is True
    assert bool(payload.get("policy", {}).get("applied", False)) is True


def test_convergence_self_heal_v06_driver_policy_and_guard() -> None:
    drift_forecast = {"likelihood": 0.58, "level": "Medium", "drivers": ["variance_up"]}
    anomaly = {"status": "Warning"}
    history = [{"likelihood": 0.30}, {"likelihood": 0.44}, {"likelihood": 0.58}]
    policy = {
        "over_treatment_risk": "high",
        "recommended_policy": {
            "depth_boost_bias": 0.95,
            "reset_preference": 0.90,
            "rerun_priority": 0.95,
            "guard_max_depth_boost": 1,
        },
        "driver_policy": {
            "variance_up": {
                "sample_count": 5,
                "prefer_depth_boost2": True,
                "prefer_reset": True,
            }
        },
    }
    payload = evaluate_convergence_self_heal_v06(drift_forecast, anomaly, history, policy, window_days=7)
    actions = payload.get("actions", {})
    reasons = payload.get("reasons", [])
    assert payload.get("triggered") is True
    assert int(actions.get("heal_depth_boost", 0)) == 1
    assert bool(actions.get("reset_filter_weights", False)) is False
    assert "policy_depth_guard" in reasons
    assert "policy_over_treatment_reset_guard" in reasons


def test_convergence_self_heal_v06_civilization_adjustments_applied() -> None:
    drift_forecast = {"likelihood": 0.52, "level": "Medium", "drivers": ["variance_up"]}
    anomaly = {"status": "Warning"}
    history = [{"likelihood": 0.35}, {"likelihood": 0.46}, {"likelihood": 0.52}]
    policy = {
        "recommended_policy": {
            "depth_boost_bias": 0.9,
            "reset_preference": 0.4,
            "rerun_priority": 0.9,
            "guard_max_depth_boost": 3,
        },
        "civilization_insight": {
            "status": "critical",
            "diversity_risk": 0.8,
            "bias_risk": 0.7,
            "pressure_risk": 0.6,
            "overall_stability": 0.3,
            "warnings": ["diversity_risk", "bias_risk"],
        },
        "civilization_adjustments": {
            "depth_limit": 1,
            "reset_boost": 0.8,
            "branch_bias": "conservative",
            "mode": "safe",
        },
    }
    payload = evaluate_convergence_self_heal_v06(drift_forecast, anomaly, history, policy, {}, window_days=7)
    actions = payload.get("actions", {})
    reasons = payload.get("reasons", [])
    assert payload.get("triggered") is True
    assert bool(actions.get("reset_filter_weights", False)) is True
    assert int(actions.get("heal_depth_boost", 0)) <= 1
    assert "civilization_safe_mode" in reasons
    assert "civilization_depth_limit" in reasons
