from __future__ import annotations

import math

import no_stall_ai.no_stall.codegen.meta_policy_mode_router as router
from no_stall_ai.no_stall.codegen.meta_policy_mode_router import (
    compute_mode_bias,
    compute_kernel_mode_bias,
    route_mode_bias_to_step_mode,
)


def test_meta_policy_mode_router_core() -> None:
    b1 = compute_mode_bias("Stable", "Converging", 0.85)
    b2 = compute_mode_bias("Unstable", "Turbulent", 0.35)

    assert 0.0 <= b1 <= 0.05
    assert 0.0 <= b2 <= 0.05
    assert b2 >= b1

    routed = route_mode_bias_to_step_mode("research_opt", b2)
    assert "mode_after_meta_policy" in routed
    assert routed["retry_boost"] >= 0.0
    assert routed["explore_boost"] >= 0.0
    assert routed["depth_boost"] >= 0.0


def test_kernel_bias_injection_safe(monkeypatch) -> None:
    monkeypatch.setattr(
        router,
        "get_latest_kernel_bias",
        lambda: {"ok": 1.0, "bad1": float("nan"), "bad2": float("inf")},
    )
    kb = compute_kernel_mode_bias()
    assert isinstance(kb, float)
    assert not math.isnan(kb)
    assert 0.0 <= kb <= 0.01
