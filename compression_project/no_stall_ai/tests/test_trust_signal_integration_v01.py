"""
Tests for Phase 5.1 Stage 8: Trust Signal Integration (overlay).

Stage 8 lets NoStall's existing phase7c trust-decay signals speak into the FROZEN
Stage 5 stability gate, with no frozen-code edit. The decisive test is #5: enough
degradation must keep the HARD governance gate shut even on otherwise clean,
diverse, sufficient outcomes.

  1. no active degradation signals -> outcomes returned unchanged (identity)
  2. each phase7c signal maps to its documented Stage 5 token
  3. benign signals already on an outcome are preserved and stay benign
  4. enriched outcomes raise Stage 5 self_destruction_risk vs un-enriched
  5. enough degradation -> Stage 5 unlock blocked even when otherwise clean
  6. decay_factor is passthrough-only (recorded in report, not on the outcome)
  7. enriched outcomes feed StabilityMonitorV01.evaluate with no glue
  8. Stage 5 public behavior is unchanged when Stage 8 is not used (freeze guard)
"""

import json
from pathlib import Path

import pytest

from no_stall.promotion.promotion_decision_v01 import (
    PromotionDecision,
    GOVERNANCE_UNVALIDATED_CEILING,
)
from no_stall.promotion.stability_monitor_v01 import (
    StabilityMonitorV01,
    PostPromotionOutcome,
)
from no_stall.promotion.trust_signal_integration_v01 import (
    TrustSignalIntegrationV01,
    SIGNAL_TOKEN_MAP,
    active_tokens,
    build_integration_report,
)


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


class Signals:
    """Duck-typed DegradationSignals stub (phase7c not imported)."""

    def __init__(self, **kwargs):
        for attr in SIGNAL_TOKEN_MAP:
            setattr(self, attr, bool(kwargs.get(attr, False)))


def _outcome(i, *, result="success", env=None, pid=None, signals=None):
    return PostPromotionOutcome(
        outcome_id=f"oc_{i}",
        decision_id="promotion_cluster_00",
        cluster_id="cluster_00",
        timestamp=f"2026-06-18T00:00:{i:02d}Z",
        result=result,
        environment=env or f"env_{i % 3}",
        participant_id=pid or f"user_{i % 4}",
        signals=list(signals or []),
    )


def _clean_outcomes(n=12):
    """Clean, diverse, sufficient outcomes that Stage 5 would unlock on."""
    return [_outcome(i) for i in range(n)]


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


# --------------------------------------------------------------------------
# 1. no active signals -> unchanged
# --------------------------------------------------------------------------


def test_no_signals_returns_unchanged():
    outcomes = _clean_outcomes(5)
    enriched = TrustSignalIntegrationV01().enrich(outcomes, Signals())
    assert [o.signals for o in enriched] == [o.signals for o in outcomes]


# --------------------------------------------------------------------------
# 2. each signal maps to its documented token
# --------------------------------------------------------------------------


@pytest.mark.parametrize("attr,token", list(SIGNAL_TOKEN_MAP.items()))
def test_each_signal_maps_to_token(attr, token):
    assert active_tokens(Signals(**{attr: True})) == [token]
    enriched = TrustSignalIntegrationV01().enrich(
        [_outcome(0)], Signals(**{attr: True})
    )
    assert token in enriched[0].signals


def test_all_signals_map_to_all_tokens():
    sig = Signals(**{a: True for a in SIGNAL_TOKEN_MAP})
    assert active_tokens(sig) == list(SIGNAL_TOKEN_MAP.values())


# --------------------------------------------------------------------------
# 3. benign signals preserved and stay benign
# --------------------------------------------------------------------------


def test_benign_signals_preserved():
    o = _outcome(0, signals=["monitor_retry_backoff_latency", "watch_trust"])
    enriched = TrustSignalIntegrationV01().enrich([o], Signals(pressure_increasing=True))
    # Original benign signals are still there, in order, plus the new token.
    assert enriched[0].signals[:2] == ["monitor_retry_backoff_latency", "watch_trust"]
    assert "degradation_pressure" in enriched[0].signals


def test_overlay_is_idempotent():
    o = _outcome(0, signals=["latency_regression"])
    enriched = TrustSignalIntegrationV01().enrich(
        [o], Signals(recovery_latency_increasing=True)
    )
    assert enriched[0].signals.count("latency_regression") == 1


# --------------------------------------------------------------------------
# 4. enriched outcomes raise self_destruction_risk
# --------------------------------------------------------------------------


def test_enrichment_raises_self_destruction_risk():
    decision = _decision()
    monitor = StabilityMonitorV01()
    outcomes = _clean_outcomes(12)

    base = monitor.evaluate(decision, outcomes)
    enriched = TrustSignalIntegrationV01().enrich(
        outcomes, Signals(pressure_increasing=True)
    )
    after = monitor.evaluate(decision, enriched)

    assert after.self_destruction_risk > base.self_destruction_risk


# --------------------------------------------------------------------------
# 5. DECISIVE: enough degradation blocks unlock on clean outcomes
# --------------------------------------------------------------------------


def test_degradation_blocks_governance_unlock():
    decision = _decision()
    monitor = StabilityMonitorV01()
    outcomes = _clean_outcomes(12)

    # Without Stage 8 these clean/diverse/sufficient outcomes unlock the gate.
    base = monitor.evaluate(decision, outcomes)
    assert base.governance_unlocked is True

    # With real trust decay overlaid, the HARD gate must stay shut.
    enriched = TrustSignalIntegrationV01().enrich(
        outcomes, Signals(timeout_rate_increasing=True, recovery_latency_increasing=True)
    )
    after = monitor.evaluate(decision, enriched)
    assert after.governance_unlocked is False
    assert after.self_destruction_risk > 0.15


# --------------------------------------------------------------------------
# 6. decay_factor is passthrough-only
# --------------------------------------------------------------------------


def test_decay_factor_not_written_on_outcome():
    outcomes = _clean_outcomes(3)
    enriched = TrustSignalIntegrationV01().enrich(
        outcomes, Signals(pressure_increasing=True), decay_factor=0.72
    )
    # The frozen outcome has no decay field; signals only carry the token.
    assert not hasattr(enriched[0], "decay_factor")
    assert all("0.72" not in s for s in enriched[0].signals)


def test_decay_factor_recorded_in_report(tmp_path):
    path = tmp_path / "outcomes.jsonl"
    lines = [json.dumps({
        "outcome_id": f"oc_{i}", "decision_id": "promotion_cluster_00",
        "cluster_id": "cluster_00", "timestamp": "", "result": "success",
        "signals": [],
    }) for i in range(3)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    report = build_integration_report(path, ["pressure_increasing"], decay_factor=0.72)
    assert report["decay_factor"] == 0.72
    assert report["active_tokens"] == ["degradation_pressure"]
    assert report["signals_added"] == 3


# --------------------------------------------------------------------------
# 7. enriched outcomes feed evaluate with no glue
# --------------------------------------------------------------------------


def test_enriched_outcomes_feed_evaluate_directly():
    decision = _decision()
    enriched = TrustSignalIntegrationV01().enrich(
        _clean_outcomes(12), Signals(variance_increasing=True)
    )
    # Should be plain PostPromotionOutcome instances accepted as-is.
    assert all(isinstance(o, PostPromotionOutcome) for o in enriched)
    assessment = StabilityMonitorV01().evaluate(decision, enriched)
    assert assessment.outcome_count == 12


# --------------------------------------------------------------------------
# 8. freeze guard: Stage 5 unchanged when Stage 8 not used
# --------------------------------------------------------------------------


def test_stage5_unchanged_without_stage8():
    decision = _decision()
    monitor = StabilityMonitorV01()
    outcomes = _clean_outcomes(12)

    a1 = monitor.evaluate(decision, outcomes)
    # Running Stage 8 with no active signals must not perturb Stage 5's verdict.
    passthrough = TrustSignalIntegrationV01().enrich(outcomes, Signals())
    a2 = monitor.evaluate(decision, passthrough)

    assert a1.stability_status == a2.stability_status
    assert a1.governance_unlocked == a2.governance_unlocked
    assert a1.self_destruction_risk == a2.self_destruction_risk
    assert a1.projected_governance == a2.projected_governance
