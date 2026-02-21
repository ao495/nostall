from __future__ import annotations

from no_stall_ai.no_stall.map_kernel.map_kernel_processor import update_explore_stabilize_ratio


def test_c5_explore_decreases_on_high_drift_avg() -> None:
    e, s = update_explore_stabilize_ratio(0.5, 0.5, drift_avg_5=0.40, drift_target=0.20)
    assert e < 0.5
    assert abs((e + s) - 1.0) < 1e-9


def test_c5_explore_increases_on_low_drift_avg() -> None:
    e, s = update_explore_stabilize_ratio(0.5, 0.5, drift_avg_5=0.05, drift_target=0.20)
    assert e > 0.5
    assert abs((e + s) - 1.0) < 1e-9


def test_c5_ratio_sum_one_on_target() -> None:
    e, s = update_explore_stabilize_ratio(0.7, 0.3, drift_avg_5=0.20, drift_target=0.20)
    assert abs((e + s) - 1.0) < 1e-9

