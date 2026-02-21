from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_coherence_audit import (
    classify_meta_policy_coherence_state,
    classify_meta_policy_self_audit_state,
    compute_meta_policy_coherence_influence,
    compute_meta_policy_coherence_score,
)


def test_meta_policy_coherence_audit_core() -> None:
    vectors = [
        [0.10, 0.20, 0.30],
        [0.11, 0.21, 0.31],
        [0.12, 0.22, 0.32],
    ]
    score = compute_meta_policy_coherence_score(
        policy_vectors=vectors,
        drift_series=[0.05, 0.04, 0.03],
        stability_series=[0.60, 0.66, 0.72],
        transition_intensity_series=[0.15, 0.10, 0.08],
    )
    state = classify_meta_policy_coherence_state(score)
    audit = classify_meta_policy_self_audit_state(
        coherence_score=score,
        coherence_state=state,
        meta_policy_phase="Converging",
        stability_index=0.72,
        drift_avg=0.03,
        transition_intensity=0.08,
    )
    influence = compute_meta_policy_coherence_influence(score, state, audit)

    assert 0.0 <= score <= 1.0
    assert state in {"coherent", "mixed", "divergent"}
    assert audit in {
        "Overfit_policy",
        "Underfit_policy",
        "Exploration_bias",
        "Stability_bias",
        "Balanced_policy",
    }
    assert 0.0 <= influence <= 0.02

