from __future__ import annotations

import pytest

from no_stall_ai.no_stall.codegen.forecast_stability_gate import (
    apply_forecast_stability_gate,
    compute_forecast_stability,
)


def test_compute_forecast_stability_basic() -> None:
    flat = [{"forecast": 0.5}, {"forecast": 0.5}, {"forecast": 0.5}]
    noisy = [{"forecast": 0.1}, {"forecast": 0.9}, {"forecast": 0.2}]
    s_flat = compute_forecast_stability(flat, window=3)
    s_noisy = compute_forecast_stability(noisy, window=3)
    assert s_flat == pytest.approx(1.0)
    assert 0.0 <= s_noisy <= 1.0
    assert s_noisy < s_flat


def test_apply_forecast_stability_gate_range() -> None:
    assert apply_forecast_stability_gate(0.8, 1.0) == pytest.approx(0.8)
    assert apply_forecast_stability_gate(0.8, 0.0) == pytest.approx(0.4)
