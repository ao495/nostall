"""
Tests for Phase 5.1 Stage 7+8 composable runner.

The runner is WIRING + OBSERVATION only: COLLECT -> OVERLAY -> EVALUATE, with no
new judgment. Tests guard that contract and that the freeze still holds.

  1. clean outcomes + no degradation -> existing unlock behavior unchanged
  2. clean outcomes + degradation -> governance_unlocked=False after overlay
  3. existing signals are preserved
  4. duplicate signals do not multiply (idempotent overlay)
  5. benign signals are not stripped
  6. duck-typed trust object (no phase7c concrete class) works
  7. runner does not mutate the input outcomes
  8. call order is COLLECT -> OVERLAY -> EVALUATE
  9. decay_factor surfaces in result but is not written on the outcome
 10. enable_trust_overlay=False is true passthrough
"""

import pytest

from no_stall.promotion.promotion_decision_v01 import (
    PromotionDecision,
    GOVERNANCE_UNVALIDATED_CEILING,
)
from no_stall.promotion.stability_monitor_v01 import (
    PostPromotionOutcome,
    StabilityMonitorV01,
)
from no_stall.promotion.outcome_collector_v01 import OutcomeCollectorV01
from no_stall.promotion.trust_signal_integration_v01 import (
    TrustSignalIntegrationV01,
    SIGNAL_TOKEN_MAP,
)
from no_stall.promotion.stage78_composable_runner_v01 import (
    Stage78ComposableRunnerV01,
    Stage78RunResult,
    result_to_dict,
)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


class Signals:
    """Duck-typed DegradationSignals stub (phase7c not imported)."""

    def __init__(self, **kwargs):
        for attr in SIGNAL_TOKEN_MAP:
            setattr(self, attr, bool(kwargs.get(attr, False)))


def _decision():
    return PromotionDecision(
        decision_id="promotion_cluster_00",
        cluster_id="cluster_00",
        source_theme="VALIDATION",
        promotion_type="SOFT",
        confidence=0.877, frequency=1.0, impact=0.865,
        governance=GOVERNANCE_UNVALIDATED_CEILING, risk=0.10, final_score=0.775,
        rationale=["SOFT decision"],
        required_actions=["Route through soft_gate_v01", "Collect outcomes"],
    )


def _outcome(i, *, result="success", signals=None):
    return PostPromotionOutcome(
        outcome_id=f"oc_{i}",
        decision_id="promotion_cluster_00",
        cluster_id="cluster_00",
        timestamp=f"2026-06-18T00:00:{i:02d}Z",
        result=result,
        environment=f"env_{i % 3}",
        participant_id=f"user_{i % 4}",
        signals=list(signals or []),
    )


def _clean(n=12):
    return [_outcome(i) for i in range(n)]


# --------------------------------------------------------------------------
# 1 & 2: the decisive pair
# --------------------------------------------------------------------------


def test_no_degradation_preserves_unlock():
    res = Stage78ComposableRunnerV01().run(_decision(), _clean(12), Signals())
    assert res.overlay_applied is False
    assert res.injected_tokens == ()
    assert res.governance_unlocked is True


def test_degradation_blocks_unlock():
    res = Stage78ComposableRunnerV01().run(
        _decision(), _clean(12),
        Signals(timeout_rate_increasing=True, recovery_latency_increasing=True),
    )
    assert res.overlay_applied is True
    assert res.governance_unlocked is False
    assert res.evaluation.self_destruction_risk > 0.15


# --------------------------------------------------------------------------
# 3-5: signal handling
# --------------------------------------------------------------------------


def test_existing_signals_preserved():
    o = _outcome(0, signals=["domain_specific_marker"])
    res = Stage78ComposableRunnerV01().run(
        _decision(), [o], Signals(pressure_increasing=True)
    )
    assert "domain_specific_marker" in res.enriched_outcomes[0].signals
    assert "degradation_pressure" in res.enriched_outcomes[0].signals


def test_duplicate_signals_not_multiplied():
    o = _outcome(0, signals=["latency_regression"])
    res = Stage78ComposableRunnerV01().run(
        _decision(), [o], Signals(recovery_latency_increasing=True)
    )
    assert res.enriched_outcomes[0].signals.count("latency_regression") == 1


def test_benign_signals_not_stripped():
    o = _outcome(0, signals=["monitor_retry_backoff_latency", "watch_trust"])
    res = Stage78ComposableRunnerV01().run(
        _decision(), [o], Signals(variance_increasing=True)
    )
    sigs = res.enriched_outcomes[0].signals
    assert "monitor_retry_backoff_latency" in sigs
    assert "watch_trust" in sigs


# --------------------------------------------------------------------------
# 6: duck typing
# --------------------------------------------------------------------------


def test_duck_typed_trust_object():
    class Bare:
        pressure_increasing = True  # only one attr defined; others absent
    res = Stage78ComposableRunnerV01().run(_decision(), _clean(12), Bare())
    assert "degradation_pressure" in res.enriched_outcomes[0].signals


# --------------------------------------------------------------------------
# 7: no input mutation
# --------------------------------------------------------------------------


def test_runner_does_not_mutate_input():
    outcomes = _clean(6)
    snapshot = [list(o.signals) for o in outcomes]
    Stage78ComposableRunnerV01().run(
        _decision(), outcomes, Signals(pressure_increasing=True)
    )
    assert [o.signals for o in outcomes] == snapshot


# --------------------------------------------------------------------------
# 8: call order COLLECT -> OVERLAY -> EVALUATE
# --------------------------------------------------------------------------


def test_call_order_collect_overlay_evaluate():
    order = []

    class SpyCollector(OutcomeCollectorV01):
        def collect_from_soft_gate_audit(self, records, **kw):
            order.append("collect")
            return super().collect_from_soft_gate_audit(records, **kw)

    class SpyIntegrator(TrustSignalIntegrationV01):
        def enrich(self, outcomes, degradation_signals, **kw):
            order.append("overlay")
            return super().enrich(outcomes, degradation_signals, **kw)

    class SpyMonitor(StabilityMonitorV01):
        def evaluate(self, decision, outcomes):
            order.append("evaluate")
            return super().evaluate(decision, outcomes)

    runner = Stage78ComposableRunnerV01(
        collector=SpyCollector(), integrator=SpyIntegrator(), monitor=SpyMonitor()
    )
    records = [
        {"decision_id": "promotion_cluster_00", "cluster_id": "cluster_00",
         "action": "warn", "enforcement": False, "timestamp": f"t{i}"}
        for i in range(6)
    ]
    runner.run_from_audit(_decision(), records, Signals(pressure_increasing=True))
    assert order == ["collect", "overlay", "evaluate"]


# --------------------------------------------------------------------------
# 9: decay_factor passthrough
# --------------------------------------------------------------------------


def test_decay_factor_surfaces_but_not_on_outcome():
    res = Stage78ComposableRunnerV01().run(
        _decision(), _clean(3), Signals(pressure_increasing=True), decay_factor=0.72
    )
    assert res.decay_factor == 0.72
    assert result_to_dict(res)["decay_factor"] == 0.72
    assert not hasattr(res.enriched_outcomes[0], "decay_factor")


# --------------------------------------------------------------------------
# 10: overlay disabled == passthrough
# --------------------------------------------------------------------------


def test_overlay_disabled_is_passthrough():
    decision = _decision()
    outcomes = _clean(12)
    sig = Signals(timeout_rate_increasing=True)

    on = Stage78ComposableRunnerV01().run(decision, outcomes, sig)
    off = Stage78ComposableRunnerV01().run(
        decision, outcomes, sig, enable_trust_overlay=False
    )

    # Same outcomes, overlay off -> identical to plain Stage 5 on raw outcomes.
    assert off.overlay_applied is False
    assert off.injected_tokens == ()
    assert off.enriched_outcomes == tuple(outcomes)
    baseline = StabilityMonitorV01().evaluate(decision, outcomes)
    assert off.evaluation.governance_unlocked == baseline.governance_unlocked
    # And the overlay actually changed the verdict, proving the A/B is meaningful.
    assert on.governance_unlocked != off.governance_unlocked
