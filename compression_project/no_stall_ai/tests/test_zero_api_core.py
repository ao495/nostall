from __future__ import annotations

from no_stall_ai.no_stall.map_kernel.zero_api_core import run_zero_api_core


def _state() -> dict:
    return {
        "laws": {
            "drift_correction_law": {"weight": 1.0, "enabled": True},
            "consistency_law": {"weight": 1.0, "enabled": True},
            "future_attractor_law": {"weight": 1.0, "enabled": True},
            "cost_efficiency_law": {"weight": 1.0, "enabled": True},
        },
        "constraints": {
            "max_runtime_ms": 20000,
            "max_depth": 8,
            "max_drift": 0.5,
            "forbidden_modes": [],
        },
        "explore_stabilize_ratio": {"explore": 0.5, "stabilize": 0.5},
    }


def test_zero_api_core_selects_stabilize_on_high_drift() -> None:
    out = run_zero_api_core(
        _state(),
        {
            "drift": 0.9,
            "ambiguity": 0.1,
            "score": 0.4,
            "goal_distance": 0.8,
            "runtime_ms": 1000,
            "target_depth_hint": 6,
        },
    )
    assert out["selection"]["next_mode"] == "stabilize"
    assert "drift_guard" in out["selection"]["guard_reasons"]


def test_zero_api_core_respects_forbidden_modes() -> None:
    st = _state()
    st["constraints"]["forbidden_modes"] = ["converge"]
    out = run_zero_api_core(
        st,
        {
            "drift": 0.1,
            "ambiguity": 0.1,
            "score": 0.9,
            "success_trend": 0.8,
            "goal_distance": 0.1,
            "runtime_ms": 1000,
            "target_depth_hint": 5,
        },
    )
    assert out["selection"]["next_mode"] == "continue"
    assert "forbidden_mode_fallback" in out["selection"]["guard_reasons"]


def test_zero_api_core_converges_when_goal_close_and_confident() -> None:
    out = run_zero_api_core(
        _state(),
        {
            "drift": 0.1,
            "ambiguity": 0.0,
            "score": 0.9,
            "success_trend": 0.7,
            "goal_distance": 0.05,
            "runtime_ms": 500,
            "target_depth_hint": 4,
        },
    )
    assert out["selection"]["next_mode"] == "converge"
    assert out["selection"]["confidence"] >= 0.6


def test_zero_api_core_returns_perspective_and_law_terms() -> None:
    out = run_zero_api_core(
        _state(),
        {
            "drift": 0.2,
            "ambiguity": 0.3,
            "score": 0.6,
            "goal_distance": 0.4,
            "runtime_ms": 900,
            "target_depth_hint": 3,
        },
    )
    assert "perspectives" in out
    assert "law_core" in out
    assert "selection" in out
    assert 0.0 <= out["law_core"]["total_score"] <= 1.0

