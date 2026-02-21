from __future__ import annotations

from no_stall_ai.no_stall.codegen.meta_policy_coherence_audit import (
    compute_meta_policy_coherence_influence,
)


def test_meta_policy_coherence_score_effect() -> None:
    base = 1.2
    influence = compute_meta_policy_coherence_influence(
        coherence_score=0.78,
        coherence_state="coherent",
        self_audit_state="Balanced_policy",
    )
    after = base * (1.0 + influence)

    assert 0.0 <= influence <= 0.02
    assert after >= base

