from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_extractor import compute_meta_policy_fingerprint


def test_meta_policy_extractor_vector_shape_and_range() -> None:
    payload = {
        "fusion_global_stability": 0.82,
        "fusion_xp_regime": "B",
        "fusion_distribution_xp_alpha_regime": 0.11,
        "fusion_distribution_xp_decay_regime": 0.91,
        "fusion_distribution_xp_boost_regime": 0.03,
        "fusion_stable_pattern_final_prior": 0.42,
        "fusion_stable_pattern_forecast_prior_used": 0.27,
        "fusion_stable_pattern_temporal_weight": 0.66,
        "fusion_stable_pattern_drift": -0.08,
        "fusion_forecast_stability_index": 0.77,
        "fusion_propagation_bias": 0.02,
        "fusion_mini_policy_bias_final": 0.01,
        "fusion_step_policy_bias_final": 0.007,
        "fusion_mode_policy_bias_final": 0.003,
        "fusion_score_after_xp_regime": 1.1,
    }
    out = compute_meta_policy_fingerprint(payload)
    vector = out.get("policy_vector")
    assert isinstance(vector, list)
    assert len(vector) == 21
    assert all(-1.0 <= float(v) <= 1.0 for v in vector)
    assert out.get("regime") == "B"

