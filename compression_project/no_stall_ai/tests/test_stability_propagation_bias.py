from __future__ import annotations

from no_stall_ai.no_stall.codegen.stability_propagation_engine import compute_propagation_bias


def test_compute_propagation_bias_thresholds() -> None:
    assert compute_propagation_bias(0.90) == 0.04
    assert compute_propagation_bias(0.75) == 0.02
    assert compute_propagation_bias(0.55) == 0.01
    assert compute_propagation_bias(0.49) == 0.0


def test_compute_propagation_bias_non_numeric() -> None:
    assert compute_propagation_bias(None) == 0.0
    assert compute_propagation_bias("x") == 0.0

