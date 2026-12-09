"""
Tests for Phase 5 Stage 5: Stability Monitoring (loop closure).

Stage 5's whole purpose is to refuse to open the HARD governance gate until real
post-promotion stability is observed. The decisive tests are #1 (no outcomes ->
locked) and #7 (only a clean, diverse, sufficient record unlocks).

  1. few/no outcomes -> INSUFFICIENT, locked
  2. enough clean diverse outcomes -> STABLE
  3. any regression blocks unlock
  4. latency signals raise self_destruction_risk
  5. environment skew raises environment_dependency
  6. participant skew raises participant_concentration
  7. STABLE + >=10 + zero regression -> governance_unlocked, projected >= 0.80
  8. WATCH -> not unlocked
  9. DEGRADED -> negative governance_delta, governance drops below ceiling
 10. FAULT_TOLERANCE decision weights latency more than a non-FT decision
 11. rationale never empty
 12. required_actions are status-specific
 13. empty outcomes do not crash
 14. report JSON schema is stable
 15. only outcomes matching the decision/cluster are counted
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
    build_stability_report,
)


def _decision(
    *,
    promotion_type="SOFT",
    governance=GOVERNANCE_UNVALIDATED_CEILING,
    theme="VALIDATION",
    required_actions=None,
    cluster_id="cluster_00",
) -> PromotionDecision:
    return PromotionDecision(
        decision_id=f"promotion_{cluster_id}",
        cluster_id=cluster_id,
        source_theme=theme,
        promotion_type=promotion_type,
        confidence=0.877, frequency=1.0, impact=0.865,
        governance=governance, risk=0.10, final_score=0.775,
        rationale=["SOFT decision"],
        required_actions=required_actions or [
            "Route through soft_gate_v01 before hard enforcement",
            "Collect post-promotion outcome records",
            "Monitor retry/backoff latency side effects",
        ],
    )


SOFT = _decision()
# A decision with no latency/fault-tolerance emphasis.
PLAIN = _decision(
    theme="VALIDATION",
    required_actions=["Route through soft_gate_v01", "Collect outcomes"],
)


def _outcome(
    i, *, result="success", environment=None, participant_id=None,
    latency_ms=None, signals=None, decision_id="promotion_cluster_00",
    cluster_id="cluster_00",
) -> PostPromotionOutcome:
    return PostPromotionOutcome(
        outcome_id=f"o{i}",
        decision_id=decision_id,
        cluster_id=cluster_id,
        timestamp=f"2026-06-1{i % 9}T00:00:00+00:00",
        result=result,
        latency_ms=latency_ms,
        environment=environment,
        participant_id=participant_id,
        signals=signals or [],
    )


def _clean_diverse(n: int):
    """n clean successes spread across 3 environments and 3 participants."""
    envs = ["prod", "staging", "dev"]
    parts = ["p1", "p2", "p3"]
    return [
        _outcome(i, environment=envs[i % 3], participant_id=parts[i % 3],
                 latency_ms=200)
        for i in range(n)
    ]


def test_no_outcomes_is_insufficient_and_locked():
    a = StabilityMonitorV01().evaluate(SOFT, [])
    assert a.stability_status == "INSUFFICIENT"
    assert a.governance_unlocked is False
    assert a.projected_governance == pytest.approx(GOVERNANCE_UNVALIDATED_CEILING)


def test_enough_clean_diverse_outcomes_is_stable():
    a = StabilityMonitorV01().evaluate(SOFT, _clean_diverse(6))
    assert a.stability_status == "STABLE"


def test_regression_blocks_unlock():
    outcomes = _clean_diverse(12)
    outcomes[3] = _outcome(3, result="regression", environment="prod", participant_id="p1")
    a = StabilityMonitorV01().evaluate(SOFT, outcomes)
    assert a.regression_rate > 0.0
    assert a.governance_unlocked is False


def test_latency_signals_raise_self_destruction():
    calm = StabilityMonitorV01().evaluate(SOFT, _clean_diverse(10))
    noisy_outcomes = _clean_diverse(10)
    for i in range(5):
        noisy_outcomes[i] = _outcome(
            i, environment=["prod", "staging", "dev"][i % 3],
            participant_id=["p1", "p2", "p3"][i % 3],
            signals=["latency_increase"],
        )
    noisy = StabilityMonitorV01().evaluate(SOFT, noisy_outcomes)
    assert noisy.self_destruction_risk > calm.self_destruction_risk


def test_environment_skew_raises_dependency():
    skewed = [_outcome(i, environment="prod", participant_id=f"p{i%3}") for i in range(10)]
    a = StabilityMonitorV01().evaluate(SOFT, skewed)
    assert a.environment_dependency == pytest.approx(1.0)


def test_participant_skew_raises_concentration():
    skewed = [_outcome(i, environment=["prod", "staging", "dev"][i % 3],
                       participant_id="p1") for i in range(10)]
    a = StabilityMonitorV01().evaluate(SOFT, skewed)
    assert a.participant_concentration == pytest.approx(1.0)


def test_stable_sufficient_unlocks_governance():
    a = StabilityMonitorV01().evaluate(SOFT, _clean_diverse(12))
    assert a.stability_status == "STABLE"
    assert a.governance_unlocked is True
    assert a.projected_governance >= 0.80      # crosses HARD_MIN_GOVERNANCE
    assert a.governance_delta > 0.0


def test_watch_is_not_unlocked():
    # ~10% regression -> WATCH band, never unlocked.
    outcomes = _clean_diverse(10)
    outcomes[0] = _outcome(0, result="regression", environment="prod", participant_id="p1")
    a = StabilityMonitorV01().evaluate(SOFT, outcomes)
    assert a.stability_status == "WATCH"
    assert a.governance_unlocked is False


def test_degraded_lowers_governance():
    # Heavy regression -> DEGRADED, governance drops below ceiling.
    outcomes = [
        _outcome(i, result="regression" if i % 2 == 0 else "failure",
                 environment="prod", participant_id="p1")
        for i in range(10)
    ]
    a = StabilityMonitorV01().evaluate(SOFT, outcomes)
    assert a.stability_status == "DEGRADED"
    assert a.governance_delta < 0.0
    assert a.projected_governance < GOVERNANCE_UNVALIDATED_CEILING


def test_fault_tolerance_decision_weights_latency_more():
    # Only 4 of 10 flagged (fraction 0.4) so the FT multiplier stays unsaturated.
    latency_outcomes = [
        _outcome(i, environment=["prod", "staging", "dev"][i % 3],
                 participant_id=["p1", "p2", "p3"][i % 3],
                 signals=["latency_increase"] if i < 4 else [])
        for i in range(10)
    ]
    ft = StabilityMonitorV01().evaluate(SOFT, latency_outcomes)     # latency focus
    plain = StabilityMonitorV01().evaluate(
        _decision(required_actions=["Route through soft_gate_v01", "Collect outcomes"]),
        [
            PostPromotionOutcome(
                outcome_id=o.outcome_id, decision_id=o.decision_id,
                cluster_id=o.cluster_id, timestamp=o.timestamp, result=o.result,
                latency_ms=o.latency_ms, environment=o.environment,
                participant_id=o.participant_id, signals=o.signals,
            )
            for o in latency_outcomes
        ],
    )
    assert ft.latency_risk > plain.latency_risk


def test_rationale_never_empty():
    for outcomes in ([], _clean_diverse(12)):
        a = StabilityMonitorV01().evaluate(SOFT, outcomes)
        assert a.rationale and all(isinstance(s, str) and s for s in a.rationale)


def test_required_actions_status_specific():
    insufficient = StabilityMonitorV01().evaluate(SOFT, [])
    assert any("collect" in x.lower() for x in insufficient.required_actions)

    unlocked = StabilityMonitorV01().evaluate(SOFT, _clean_diverse(12))
    assert any("re-run stage 3" in x.lower() for x in unlocked.required_actions)


def test_empty_outcomes_does_not_crash():
    a = StabilityMonitorV01().evaluate(SOFT, [])
    assert a.outcome_count == 0
    assert a.stability_score == pytest.approx(1.0)   # no negative evidence yet


def test_build_stability_report_schema(tmp_path: Path):
    stage3 = {
        "version": "promotion_decision_v01",
        "decisions": [{
            "decision_id": "promotion_cluster_00",
            "cluster_id": "cluster_00",
            "source_theme": "VALIDATION",
            "promotion_type": "SOFT",
            "confidence": 0.877, "frequency": 1.0, "impact": 0.865,
            "governance": 0.70, "risk": 0.10, "final_score": 0.775,
            "rationale": ["SOFT"], "required_actions": ["Collect outcomes"],
        }],
    }
    p = tmp_path / "stage3.json"
    p.write_text(json.dumps(stage3), encoding="utf-8")

    report = build_stability_report(p)        # no outcomes file
    assert report["version"] == "stability_monitor_v01"
    assert report["num_assessments"] == 1
    assert report["any_governance_unlocked"] is False
    assert report["assessments"][0]["stability_status"] == "INSUFFICIENT"


def test_only_matching_outcomes_counted():
    mine = _clean_diverse(6)
    others = [
        _outcome(i, environment="prod", participant_id="p1",
                 decision_id="promotion_cluster_99", cluster_id="cluster_99")
        for i in range(20)
    ]
    a = StabilityMonitorV01().evaluate(SOFT, mine + others)
    assert a.outcome_count == 6
