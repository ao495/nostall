from __future__ import annotations

from no_stall_ai.no_stall.research.sandbox_breaker.evaluator_bridge_v01 import (
    SandboxEvaluatorConfigV01,
    SandboxPopulationEvaluatorV01,
)


def test_sandbox_assignment_is_stable_for_same_civilization_id() -> None:
    e1 = SandboxPopulationEvaluatorV01(SandboxEvaluatorConfigV01(seed=11))
    e2 = SandboxPopulationEvaluatorV01(SandboxEvaluatorConfigV01(seed=97))
    row = {"civilization_id": "civ_fixed_001"}

    sid1 = e1._sandbox_for_row(row, 0)
    sid2 = e1._sandbox_for_row(row, 999)
    sid3 = e2._sandbox_for_row(row, 3)

    assert sid1
    assert sid1 == sid2
    assert sid1 == sid3
