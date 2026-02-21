from __future__ import annotations

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import _build_v32_causal_risk_signals


def test_v32_flip_negative_detected() -> None:
    history = [
        {"evolution_causal_evolution_bias": 0.10},
        {"evolution_causal_evolution_bias": 0.08},
    ]
    s = _build_v32_causal_risk_signals(
        history=history,
        current_bias=-0.05,
        current_speed=1.0,
        current_vector={"score_stability": 0.1, "delta_drift": -0.1, "stability_rate": 0.1},
    )
    assert s["causal_bias_flip_negative"] is True
    assert s["causal_bias_flip"] == "positive_to_negative"


def test_v32_negative_run_detected() -> None:
    history = [
        {"evolution_causal_evolution_bias": -0.10},
        {"evolution_causal_evolution_bias": -0.08},
    ]
    s = _build_v32_causal_risk_signals(
        history=history,
        current_bias=-0.06,
        current_speed=1.0,
        current_vector={"score_stability": 0.1, "delta_drift": -0.1, "stability_rate": 0.1},
    )
    assert int(s["causal_bias_run_length"]) <= -3
    assert s["causal_bias_negative_run"] is True


def test_v32_speed_drop_detected() -> None:
    history = [
        {"evolution_causal_speed_factor": 0.96},
        {"evolution_causal_speed_factor": 0.90},
    ]
    s = _build_v32_causal_risk_signals(
        history=history,
        current_bias=0.01,
        current_speed=0.84,
        current_vector={"score_stability": 0.1, "delta_drift": -0.1, "stability_rate": 0.1},
    )
    assert int(s["causal_speed_drop_streak"]) >= 2
    assert s["causal_speed_drop"] is True


def test_v32_vector_inversion_detected() -> None:
    history = [
        {
            "evolution_causal_vector": {
                "score_stability": 0.20,
                "delta_drift": -0.20,
                "stability_rate": 0.10,
            }
        }
    ]
    s = _build_v32_causal_risk_signals(
        history=history,
        current_bias=0.01,
        current_speed=1.0,
        current_vector={
            "score_stability": -0.15,   # inversion
            "delta_drift": 0.10,        # inversion
            "stability_rate": 0.12,     # same sign
        },
    )
    assert int(s["causal_vector_inversion_count"]) >= 2
    assert s["causal_vector_inversion"] is True

