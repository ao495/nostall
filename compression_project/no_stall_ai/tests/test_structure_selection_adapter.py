from __future__ import annotations

from no_stall_ai.no_stall.structure_selection_adapter import (
    select_best_generated_mode,
    select_best_status_mini_id,
)


class _DummyMini:
    def __init__(self, mini_id: str, sigma_target: float, drift: float, trim: float) -> None:
        self.metadata = {"mini_id": mini_id}
        self.thresholds = {
            "sigma_target": sigma_target,
            "drift_sensitivity": drift,
            "trim_aggressiveness": trim,
        }


def test_select_best_status_mini_id_prefers_healthier_candidate() -> None:
    minis = [
        {"mini_id": "mini-bad", "score": 0.2, "load": 0.8},
        {"mini_id": "mini-good", "score": 0.9, "load": 0.2},
    ]
    selected = select_best_status_mini_id(
        minis=minis,
        role="reviewer",
        strategy_mode="robust_opt",
        intent="role:reviewer",
    )
    assert selected == "mini-good"


def test_select_best_generated_mode_returns_mode_and_mini_id() -> None:
    generated = {
        "OS-A": {"alignment_fix": _DummyMini("a-align", sigma_target=0.6, drift=0.4, trim=0.4)},
        "OS-B": {"alignment_fix": _DummyMini("b-align", sigma_target=0.9, drift=0.15, trim=0.25)},
    }
    selected = select_best_generated_mode(
        generated_mode_minis=generated,
        strategy_mode="robust_opt",
        intent="stability-first",
    )
    assert selected is not None
    assert selected["mode"] == "OS-B"
    assert selected["mini_id"] == "b-align"
    assert "structure_result" in selected
    assert selected["structure_result"]["success"] is True
    assert selected["structure_result"]["avg_sigma"] >= 0.0
