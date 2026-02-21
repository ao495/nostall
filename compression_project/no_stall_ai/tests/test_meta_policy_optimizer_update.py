from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_optimizer import (
    apply_meta_policy_update,
    compute_meta_policy_loss,
    compute_meta_policy_update,
    extract_meta_policy_parameters,
)


def test_meta_policy_optimizer_update_is_bounded() -> None:
    record = {
        "meta_policy_vector": [0.95, -0.95, 0.3],
        "meta_policy_stability_index": 0.30,
        "meta_policy_coherence_score": 0.20,
        "meta_policy_global_forecast_score": 0.40,
        "meta_policy_drift": {"avg_drift": 0.20},
    }
    params = extract_meta_policy_parameters(record)
    loss = compute_meta_policy_loss(record)
    update = compute_meta_policy_update(loss=loss, params=params, lr=0.03)
    out = apply_meta_policy_update(params, update)
    vec = out.get("meta_policy_vector_after_opt", [])

    assert vec
    assert all(-1.0 <= float(v) <= 1.0 for v in vec)
    assert float(out.get("meta_policy_optimizer_update_norm", 0.0)) >= 0.0

