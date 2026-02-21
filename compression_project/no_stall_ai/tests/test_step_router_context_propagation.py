from __future__ import annotations

from no_stall_ai.no_stall.codegen.step_filler_mini import fill_step_logic


def test_step_router_context_propagates_to_mini_payload() -> None:
    captured = {}

    def runner(payload: dict) -> dict:
        captured.update(payload)
        return {"value": 1}

    out = fill_step_logic(
        node_id="n_router",
        intent="propagate router context",
        data={},
        context={
            "__mini_step_runner__": runner,
            "__router_dominant_cause__": "sigma_drop",
            "__router_selected_mode__": "robust_opt",
            "__router_confidence__": 0.77,
        },
        input_schema={},
        output_schema={"value": "int"},
        constraints=[],
        prev_nodes=[],
        next_nodes=[],
        strategy_mode="research_opt",
    )
    assert out["value"] == 1
    assert captured["router_dominant_cause"] == "sigma_drop"
    assert captured["router_mode"] == "robust_opt"
    assert captured["router_confidence"] == 0.77

