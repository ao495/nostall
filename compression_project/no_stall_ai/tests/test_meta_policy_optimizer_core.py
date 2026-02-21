from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_optimizer import (
    apply_meta_policy_update,
    compute_meta_policy_loss,
    compute_meta_policy_update,
    extract_meta_policy_parameters,
)


def test_meta_policy_optimizer_core_outputs() -> None:
    record = {
        "meta_policy_vector": [0.2, -0.1, 0.0, 0.4],
        "meta_policy_stability_index": 0.72,
        "meta_policy_coherence_score": 0.61,
        "meta_policy_global_forecast_score": 0.68,
        "meta_policy_drift": {"avg_drift": 0.05},
    }
    params = extract_meta_policy_parameters(record)
    loss = compute_meta_policy_loss(record)
    update = compute_meta_policy_update(loss=loss, params=params, lr=0.03)
    out = apply_meta_policy_update(params, update)

    assert 0.0 <= loss <= 1.0
    assert isinstance(out.get("meta_policy_vector_after_opt"), list)
    assert len(out["meta_policy_vector_after_opt"]) == 4
    assert out.get("meta_policy_optimizer_update_norm") is not None
    assert out.get("meta_policy_optimizer_param_norm") is not None

