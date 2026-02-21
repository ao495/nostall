from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import ParallelDecisionPhaseControllerV061


def test_parallel_decision_phase_transition_v061_hold_rule(tmp_path: Path) -> None:
    controller = ParallelDecisionPhaseControllerV061(str(tmp_path / "out"))

    first = controller.update(0.20)  # exploring
    assert first["phase"] == "exploring"
    assert first["transition_applied"] is True
    assert first["lr_multiplier"] == 1.2

    # Candidate becomes converging, but hold rule requires 3 consecutive hits.
    step1 = controller.update(0.60)
    assert step1["phase"] == "exploring"
    assert step1["candidate_phase"] == "converging"
    assert step1["candidate_streak"] == 1
    assert step1["transition_applied"] is False

    step2 = controller.update(0.62)
    assert step2["phase"] == "exploring"
    assert step2["candidate_phase"] == "converging"
    assert step2["candidate_streak"] == 2
    assert step2["transition_applied"] is False

    step3 = controller.update(0.64)
    assert step3["phase"] == "converging"
    assert step3["transition_applied"] is True
    assert step3["lr_multiplier"] == 1.0


def test_parallel_decision_phase_transition_v061_stable_multiplier(tmp_path: Path) -> None:
    controller = ParallelDecisionPhaseControllerV061(str(tmp_path / "out"))

    controller.update(0.55)  # init converging
    controller.update(0.90)
    controller.update(0.91)
    stable = controller.update(0.92)

    assert stable["phase"] == "stable"
    assert stable["lr_multiplier"] == 0.7
