from __future__ import annotations

from no_stall_ai.no_stall import mini_evolution_manager as mem


def test_b1_role_mutation_multiplier_ordering() -> None:
    explorer = mem._role_mutation_multiplier("explorer")
    stabilizer = mem._role_mutation_multiplier("stabilizer")
    evaluator = mem._role_mutation_multiplier("evaluator")
    assert explorer > evaluator > stabilizer
    assert abs(explorer - 1.2) < 1e-9
    assert abs(stabilizer - 0.8) < 1e-9
    assert abs(evaluator - 1.0) < 1e-9

