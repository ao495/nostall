from __future__ import annotations

from no_stall_ai.no_stall.loop.meta_policy_v01 import (
    apply_meta_policy_to_decisions,
    build_meta_policy_v01,
    extract_meta_signals,
)


def test_extract_meta_signals_basic() -> None:
    rows = [
        {"evolution": {"mode": "stabilization"}, "plan_score": 0.1, "correction": {"triggered": False}},
        {"evolution": {"mode": "expansion"}, "plan_score": 0.8, "correction": {"triggered": False}},
        {"evolution": {"mode": "stabilization"}, "plan_score": 0.2, "correction": {"triggered": True}},
    ]
    sig = extract_meta_signals(rows, lookback=10)
    for k in (
        "exploration_bias",
        "consolidation_bias",
        "stability_bias",
        "reconstruction_bias",
        "policy_volatility",
        "correction_frequency",
    ):
        assert k in sig


def test_build_meta_policy_v01_ranges() -> None:
    sig = {
        "exploration_bias": 0.1,
        "consolidation_bias": 0.2,
        "stability_bias": 0.7,
        "reconstruction_bias": 0.1,
        "policy_volatility": 0.05,
        "correction_frequency": 0.1,
    }
    mp = build_meta_policy_v01(sig)
    weights = mp["meta_policy"]
    assert 0.1 <= float(weights["exploration_weight"]) <= 0.9
    assert 0.1 <= float(weights["stability_weight"]) <= 0.9
    assert 0.1 <= float(weights["risk_weight"]) <= 0.9
    assert 0.1 <= float(weights["consolidation_weight"]) <= 0.9


def test_apply_meta_policy_to_decisions_adjusts_plan() -> None:
    plan = {"mode": "risk_taking"}
    correction = {"triggered": False}
    evolution = {"mode": "stabilization", "strategy_score": 0.7}
    meta_policy = {
        "meta_policy": {
            "exploration_weight": 0.2,
            "stability_weight": 0.8,
            "risk_weight": 0.2,
            "consolidation_weight": 0.5,
        }
    }
    out = apply_meta_policy_to_decisions(plan, correction, evolution, meta_policy)
    assert out["plan"]["mode"] == "normal"
    assert out["plan"]["meta_adjusted"] is True
    assert out["correction"]["meta_guard"] == "low_risk_weight"
