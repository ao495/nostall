"""
Integration smoke: phase7c-like record -> adapter -> Stage 7+8 runner.

Proves the real-data path (not synthetic stubs hand-fed to the runner): a phase7c
PatternRecord-shaped object carrying degradation, projected by the adapter, keeps
the FROZEN Stage 5 HARD governance gate shut. This is the whole point of wiring
the adapter in - degradation observed in production cannot quietly earn HARD.
"""

from no_stall.promotion.promotion_decision_v01 import (
    PromotionDecision,
    GOVERNANCE_UNVALIDATED_CEILING,
)
from no_stall.promotion.stability_monitor_v01 import PostPromotionOutcome
from no_stall.promotion.phase7c_trust_adapter_v01 import (
    Phase7CTrustAdapterV01,
    DEGRADATION_ATTRS,
)
from no_stall.promotion.stage78_composable_runner_v01 import (
    Stage78ComposableRunnerV01,
)


class _DegStub:
    def __init__(self, **kw):
        for attr in DEGRADATION_ATTRS:
            setattr(self, attr, bool(kw.get(attr, False)))


class _PatternRecordStub:
    """phase7c PatternRecord shape: nested degradation_signals, decay_factor,
    operation_name, NO cluster_id."""

    def __init__(self, *, operation_name, decay_factor=0.82, **deg):
        self.operation_name = operation_name
        self.pattern_hash = f"hash_{operation_name}"
        self.decay_factor = decay_factor
        self.degradation_signals = _DegStub(**deg)


def _decision(cluster_id="cluster_00"):
    return PromotionDecision(
        decision_id=f"promotion_{cluster_id}",
        cluster_id=cluster_id,
        source_theme="VALIDATION",
        promotion_type="SOFT",
        confidence=0.877, frequency=1.0, impact=0.865,
        governance=GOVERNANCE_UNVALIDATED_CEILING, risk=0.10, final_score=0.775,
        rationale=["SOFT decision"],
        required_actions=["Route through soft_gate_v01", "Collect outcomes"],
    )


def _clean_outcomes(decision, n=12):
    return [
        PostPromotionOutcome(
            outcome_id=f"oc_{i}",
            decision_id=decision.decision_id,
            cluster_id=decision.cluster_id,
            timestamp=f"2026-06-20T00:00:{i:02d}Z",
            result="success",
            environment=f"env_{i % 3}",
            participant_id=f"user_{i % 4}",
            signals=[],
        )
        for i in range(n)
    ]


def test_phase7c_record_through_adapter_blocks_unlock():
    decision = _decision()
    outcomes = _clean_outcomes(decision, 12)

    # A degrading phase7c pattern, associated to the promotion cluster by a map.
    record = _PatternRecordStub(
        operation_name="retry_guard",
        decay_factor=0.78,
        timeout_rate_increasing=True,
        recovery_latency_increasing=True,
    )
    adapted = Phase7CTrustAdapterV01().adapt(
        record, cluster_map={"retry_guard": "cluster_00"}
    )
    assert adapted.cluster_id == decision.cluster_id
    assert adapted.decay_factor == 0.78

    runner = Stage78ComposableRunnerV01()
    res = runner.run(
        decision, outcomes, adapted.trust_signals,
        decay_factor=adapted.decay_factor,
    )

    assert res.overlay_applied is True
    assert res.governance_unlocked is False
    assert res.evaluation.self_destruction_risk > 0.15


def test_phase7c_record_no_degradation_preserves_unlock():
    decision = _decision()
    outcomes = _clean_outcomes(decision, 12)

    record = _PatternRecordStub(operation_name="retry_guard", decay_factor=0.99)
    adapted = Phase7CTrustAdapterV01().adapt(
        record, cluster_map={"retry_guard": "cluster_00"}
    )
    res = Stage78ComposableRunnerV01().run(
        decision, outcomes, adapted.trust_signals, decay_factor=adapted.decay_factor
    )
    # No degradation -> the clean/diverse/sufficient outcomes still unlock.
    assert res.overlay_applied is False
    assert res.governance_unlocked is True
