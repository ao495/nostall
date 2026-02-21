from __future__ import annotations

from no_stall_ai.no_stall import mini_evolution_manager as mem


def test_c4_mutation_rate_zero_bias() -> None:
    base = 0.1
    law_bias = {"consistency_law": 0.0, "drift_correction_law": 0.0}
    rate = mem._apply_kernel_mutation_rate_bias(base, law_bias)
    assert abs(rate - base) < 1e-9


def test_c4_mutation_rate_consistency_down() -> None:
    base = 0.1
    law_bias = {"consistency_law": 1.0, "drift_correction_law": 0.0}
    rate = mem._apply_kernel_mutation_rate_bias(base, law_bias)
    assert rate < base


def test_c4_skip_forbidden_mutation() -> None:
    constraints = {"forbidden_modes": ["draft", "depth:3"]}
    assert mem._skip_forbidden_mutation(constraints, "draft") is True
    assert mem._skip_forbidden_mutation(constraints, "clarify") is False

