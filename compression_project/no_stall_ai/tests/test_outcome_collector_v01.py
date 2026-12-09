"""
Tests for Phase 5 Stage 7: Real Outcome Collector.

Stage 7 only collects/normalizes. The decisive test is #14: collected outcomes
must feed StabilityMonitorV01 unchanged, so the loop runs on real data.

  1. soft_gate record -> PostPromotionOutcome
  2. decision_id / cluster_id preserved (from monitoring.source_cluster)
  3. action=warn + enforcement=False -> success
  4. validator/rejection record -> failure
  5. latency_regression signal -> regression
  6. retry/backoff required_action -> monitor_retry_backoff_latency signal (stays success)
  7. gate_results WATCH -> watch_* signals
  8. environment preserved
  9. participant_id preserved
 10. incomplete record does not crash, leans failure/warning
 11. filter by decision_id
 12. filter by cluster_id
 13. dedupe by audit_id
 14. collected outcomes feed StabilityMonitorV01 directly
"""

import pytest

from no_stall.promotion.outcome_collector_v01 import (
    OutcomeCollectorV01,
    build_collector_report,
)
from no_stall.promotion.promotion_decision_v01 import PromotionDecision
from no_stall.promotion.stability_monitor_v01 import (
    StabilityMonitorV01,
    PostPromotionOutcome,
)


COLLECTOR = OutcomeCollectorV01()


def _soft_gate_record(
    *,
    audit_id="a1",
    decision="WATCH",
    action="warn",
    enforcement=False,
    cluster="cluster_00",
    gate_results=None,
    next_actions=None,
    timestamp="2026-06-18T00:00:00+00:00",
    extra=None,
):
    rec = {
        "audit_id": audit_id,
        "timestamp": timestamp,
        "decision": decision,
        "action": action,
        "enforcement": enforcement,
        "gate_results": gate_results or {
            "evidence_freshness": "PASS",
            "trust_confidence": "WATCH",
            "pressure_profile": "PASS",
            "non_interference": "WATCH",
        },
        "next_actions": next_actions or [
            {"description": "Monitor retry/backoff latency side effects"},
        ],
        "monitoring": {"source_cluster": cluster, "decision_id": f"promotion_{cluster}"},
    }
    if extra:
        rec.update(extra)
    return rec


def test_softgate_record_becomes_outcome():
    outs = COLLECTOR.collect_from_soft_gate_audit([_soft_gate_record()])
    assert len(outs) == 1
    assert isinstance(outs[0], PostPromotionOutcome)


def test_identity_preserved():
    outs = COLLECTOR.collect_from_soft_gate_audit([_soft_gate_record()])
    assert outs[0].cluster_id == "cluster_00"
    assert outs[0].decision_id == "promotion_cluster_00"


def test_warn_enforcement_false_is_success():
    outs = COLLECTOR.collect_from_soft_gate_audit([_soft_gate_record()])
    assert outs[0].result == "success"


def test_rejection_is_failure():
    rec = {"audit_id": "r1", "status": "REJECTED", "error": "bad schema",
           "decision_output": {"decision": "WATCH"}, "monitoring": {}}
    outs = COLLECTOR.collect_from_soft_gate_audit([rec], cluster_id="cluster_00")
    assert outs[0].result == "failure"


def test_latency_regression_signal_is_regression():
    rec = _soft_gate_record(extra={"signals": ["latency_regression"]})
    outs = COLLECTOR.collect_from_soft_gate_audit([rec])
    assert outs[0].result == "regression"
    assert "latency_regression" in outs[0].signals


def test_monitor_action_signal_stays_success():
    outs = COLLECTOR.collect_from_soft_gate_audit([_soft_gate_record()])
    assert "monitor_retry_backoff_latency" in outs[0].signals
    assert outs[0].result == "success"     # watch != regression


def test_gate_watch_signals_extracted():
    outs = COLLECTOR.collect_from_soft_gate_audit([_soft_gate_record()])
    assert "watch_trust_confidence" in outs[0].signals
    assert "watch_non_interference" in outs[0].signals
    assert "non_interference_preserved" in outs[0].signals


def test_environment_preserved():
    rec = _soft_gate_record(extra={"environment": "prod"})
    outs = COLLECTOR.collect_from_soft_gate_audit([rec])
    assert outs[0].environment == "prod"


def test_participant_preserved():
    rec = _soft_gate_record(extra={"participant_id": "p7"})
    outs = COLLECTOR.collect_from_soft_gate_audit([rec])
    assert outs[0].participant_id == "p7"


def test_incomplete_record_does_not_crash():
    # No action, no decision -> unknown action -> failure (not an exception).
    rec = {"audit_id": "x", "timestamp": "", "monitoring": {"source_cluster": "c"}}
    outs = COLLECTOR.collect_from_soft_gate_audit([rec])
    assert len(outs) == 1
    assert outs[0].result == "failure"


def test_filter_by_decision_id():
    recs = [
        _soft_gate_record(audit_id="a", cluster="cluster_00"),
        _soft_gate_record(audit_id="b", cluster="cluster_99"),
    ]
    outs = COLLECTOR.collect_from_soft_gate_audit(
        recs, decision_id="promotion_cluster_00"
    )
    assert len(outs) == 1
    assert outs[0].decision_id == "promotion_cluster_00"


def test_filter_by_cluster_id():
    recs = [
        _soft_gate_record(audit_id="a", cluster="cluster_00"),
        _soft_gate_record(audit_id="b", cluster="cluster_99"),
        _soft_gate_record(audit_id="c", cluster="cluster_00"),
    ]
    outs = COLLECTOR.collect_from_soft_gate_audit(recs, cluster_id="cluster_00")
    assert len(outs) == 2
    assert all(o.cluster_id == "cluster_00" for o in outs)


def test_dedupe_by_audit_id():
    recs = [_soft_gate_record(audit_id="dup"), _soft_gate_record(audit_id="dup")]
    outs = COLLECTOR.collect_from_soft_gate_audit(recs)
    assert len(outs) == 1


def test_collected_outcomes_feed_stability_monitor():
    """The loop-closing guarantee: collector output -> Stage 5 with no glue."""
    decision = PromotionDecision(
        decision_id="promotion_cluster_00", cluster_id="cluster_00",
        source_theme="VALIDATION", promotion_type="SOFT",
        confidence=0.877, frequency=1.0, impact=0.865,
        governance=0.70, risk=0.10, final_score=0.775,
        rationale=["d"], required_actions=["Monitor retry/backoff latency"],
    )
    # 12 clean, diverse, collected outcomes.
    envs, parts = ["prod", "staging", "dev"], ["p1", "p2", "p3"]
    recs = [
        _soft_gate_record(
            audit_id=f"a{i}", cluster="cluster_00",
            extra={"environment": envs[i % 3], "participant_id": parts[i % 3],
                   "latency_ms": 200},
        )
        for i in range(12)
    ]
    outcomes = COLLECTOR.collect_from_soft_gate_audit(recs)
    assert len(outcomes) == 12

    assessment = StabilityMonitorV01().evaluate(decision, outcomes)
    assert assessment.outcome_count == 12
    assert assessment.stability_status == "STABLE"
    assert assessment.governance_unlocked is True


def test_build_collector_report_missing_file():
    # Missing audit log -> empty, no crash (sparse data is valid).
    report = build_collector_report("does/not/exist.jsonl")
    assert report["num_outcomes"] == 0
    assert report["result_distribution"] == {}
