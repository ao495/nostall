from __future__ import annotations

from no_stall_ai.no_stall.parallel.step_router_injector import inject_router_cause_into_step_context


def test_inject_router_cause_into_step_context() -> None:
    context: dict[str, object] = {}
    out = inject_router_cause_into_step_context(
        context,
        {
            "dominant_cause": "sigma_drop",
            "confidence": 0.82,
            "selected_mode": "robust_opt",
        },
    )
    assert out["__router_dominant_cause__"] == "sigma_drop"
    assert out["__router_confidence__"] == 0.82
    assert out["__router_selected_mode__"] == "robust_opt"
    assert out["router_dominant_cause"] == "sigma_drop"

