from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel import run_kernel_cycle
from no_stall_ai.no_stall.map_kernel.map_kernel_processor import apply_attractor_feedback


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_c7_feedback_collapse_boosts_drift_law(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    run_kernel_cycle(
        {
            "mini_id": "m1",
            "cycle_id": "c1",
            "score": 0.1,
            "drift": 0.6,
            "drift_avg_5": 0.5,
            "success_trend": -0.1,
            "rule_update_intensity": 0.0,
            "attractor_feedback_interval": 1,
            "runtime_ms": 500,
            "mode_used": "draft",
            "law_hits": {},
            "success": False,
        },
        state_path=state_path,
        log_path=tmp_path / "log.jsonl",
        recommendation_path=tmp_path / "rec.json",
    )
    st = _read_json(state_path)
    assert st["attractor_forecast"]["last_state"] == "collapse"
    assert st["attractor_forecast"]["last_feedback"] == "boost_drift_correction_law"


def test_c7_feedback_growth_boosts_consistency_law(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    run_kernel_cycle(
        {
            "mini_id": "m2",
            "cycle_id": "c2",
            "score": 0.9,
            "drift": 0.1,
            "drift_avg_5": 0.1,
            "success_trend": 0.1,
            "rule_update_intensity": 0.0,
            "attractor_feedback_interval": 1,
            "runtime_ms": 400,
            "mode_used": "stabilize",
            "law_hits": {},
            "success": True,
        },
        state_path=state_path,
        log_path=tmp_path / "log.jsonl",
        recommendation_path=tmp_path / "rec.json",
    )
    st = _read_json(state_path)
    assert st["attractor_forecast"]["last_state"] == "growth"
    assert st["attractor_forecast"]["last_feedback"] == "boost_consistency_law"


def test_c7_feedback_exploration_raises_explore_ratio(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    run_kernel_cycle(
        {
            "mini_id": "m3",
            "cycle_id": "c3",
            "score": 0.5,
            "drift": 0.2,
            "drift_avg_5": 0.2,
            "success_trend": 0.0,
            "rule_update_intensity": 0.5,
            "attractor_feedback_interval": 1,
            "runtime_ms": 500,
            "mode_used": "explore",
            "law_hits": {},
            "success": True,
        },
        state_path=state_path,
        log_path=tmp_path / "log.jsonl",
        recommendation_path=tmp_path / "rec.json",
    )
    st = _read_json(state_path)
    assert st["attractor_forecast"]["last_state"] == "exploration"
    assert st["attractor_forecast"]["last_feedback"] == "raise_explore_ratio"
    assert st["explore_stabilize_ratio"]["explore"] > 0.5


def test_c7_feedback_stability_increases_law_update_interval(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    run_kernel_cycle(
        {
            "mini_id": "m4",
            "cycle_id": "c4",
            "score": 0.5,
            "drift": 0.25,
            "drift_avg_5": 0.25,
            "success_trend": 0.0,
            "rule_update_intensity": 0.0,
            "attractor_feedback_interval": 1,
            "runtime_ms": 500,
            "mode_used": "draft",
            "law_hits": {},
            "success": True,
        },
        state_path=state_path,
        log_path=tmp_path / "log.jsonl",
        recommendation_path=tmp_path / "rec.json",
    )
    st = _read_json(state_path)
    assert st["attractor_forecast"]["last_state"] == "stability"
    assert st["attractor_forecast"]["last_feedback"] == "increase_law_update_interval"
    assert st["law_update_interval"] >= 12


def test_c7_feedback_law_weights_are_capped() -> None:
    state = {
        "laws": {
            "drift_correction_law": {"weight": 1.99, "enabled": True},
            "consistency_law": {"weight": 1.99, "enabled": True},
        },
        "explore_stabilize_ratio": {"explore": 0.5, "stabilize": 0.5},
        "law_update_interval": 10,
    }
    apply_attractor_feedback(state, "collapse")
    apply_attractor_feedback(state, "growth")
    assert state["laws"]["drift_correction_law"]["weight"] <= 2.0
    assert state["laws"]["consistency_law"]["weight"] <= 2.0


def test_c7_feedback_law_update_interval_is_capped() -> None:
    state = {
        "laws": {},
        "explore_stabilize_ratio": {"explore": 0.5, "stabilize": 0.5},
        "law_update_interval": 19,
    }
    apply_attractor_feedback(state, "stability")
    apply_attractor_feedback(state, "stability")
    assert state["law_update_interval"] == 20
