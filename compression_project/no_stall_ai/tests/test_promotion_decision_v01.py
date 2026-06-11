"""
Tests for Phase 5 Stage 3: Rule Promotion Decision Logic.

Deterministic coverage (no LLM in v0.1). Fixtures flow through the real
Stage 1 -> Stage 2 -> Stage 3 pipeline so the tests also guard integration.

  1. A RULE_CANDIDATE cluster yields a PromotionDecision
  2. cluster_strength flows into confidence
  3. support flows into frequency
  4. full role coverage (validation/recovery/fault_tolerance) lifts impact
  5. governance is capped (suppresses HARD on first pass)
  6. high risk prevents HARD (classifier unit test)
  7. high confidence + medium governance -> SOFT (canonical cluster_00)
  8. a weak cluster -> OBSERVE
  9. a very weak singleton -> REJECT
 10. rationale is never empty
 11. required_actions are promotion-type specific (and role-aware)
 12. empty network does not crash
 13. classifier emits HARD only when every HARD gate is satisfied
"""

import pytest

from no_stall.promotion.evidence_convergence_v01 import ConvergenceResult
from no_stall.promotion.pattern_network_v01 import (
    PatternNetwork,
    PatternNetworkBuilder,
)
from no_stall.promotion.promotion_decision_v01 import (
    PromotionDecisionEngine,
    PromotionDecision,
    classify_promotion_type,
    GOVERNANCE_UNVALIDATED_CEILING,
)


def _result(name, *, strength, support, independence, keywords):
    return ConvergenceResult(
        pattern_name=name,
        support=support,
        independence=independence,
        consistency=1.0,
        coverage=1.0,
        convergence_strength=strength,
        matched_keywords=sorted(keywords),
        sample_texts=[],
    )


# Canonical execution-stabilization cluster (mirrors real experience_db output).
JSON = _result(
    "JSON_Schema_Error_Handling",
    strength=0.928, support=150, independence=10,
    keywords=["json", "schema", "validate", "validator", "fallback", "parse", "mismatch"],
)
CONFIG = _result(
    "Config_Recovery_Robustness",
    strength=0.702, support=12, independence=4,
    keywords=["config", "drift", "recovery", "repair", "schema", "warnings"],
)
RETRY = _result(
    "Retry_Backoff_Strategy",
    strength=0.643, support=42, independence=2,
    keywords=["retry", "backoff", "network", "timeout"],
)


def _evaluate(results):
    network = PatternNetworkBuilder().build(results)
    return network, PromotionDecisionEngine().evaluate(network)


def _cluster0():
    _, decisions = _evaluate([JSON, CONFIG, RETRY])
    return decisions[0]


def test_rule_candidate_yields_decision():
    _, decisions = _evaluate([JSON, CONFIG, RETRY])
    assert len(decisions) == 1
    assert isinstance(decisions[0], PromotionDecision)
    assert decisions[0].cluster_id == "cluster_00"


def test_cluster_strength_flows_into_confidence():
    network, decisions = _evaluate([JSON, CONFIG, RETRY])
    assert decisions[0].confidence == pytest.approx(
        network.clusters[0].cluster_strength, abs=1e-6
    )


def test_support_flows_into_frequency():
    # total support 204 saturates frequency at 1.0
    d = _cluster0()
    assert d.frequency == pytest.approx(1.0, abs=1e-6)


def test_full_role_coverage_lifts_impact():
    d_full = _cluster0()
    # A single-role cluster (JSON only) has no pipeline coverage or edges.
    _, single = _evaluate([JSON])
    assert d_full.impact > single[0].impact
    assert d_full.impact >= 0.7      # full pipeline + edges


def test_governance_is_capped():
    d = _cluster0()
    assert d.governance <= GOVERNANCE_UNVALIDATED_CEILING
    assert d.governance == pytest.approx(GOVERNANCE_UNVALIDATED_CEILING, abs=1e-6)


def test_high_risk_prevents_hard():
    # Even with an otherwise HARD-worthy profile, risk above the gate blocks HARD.
    t = classify_promotion_type(
        confidence=0.95, impact=0.9, governance=0.9, risk=0.5, final_score=0.9
    )
    assert t != "HARD"


def test_canonical_cluster_is_soft():
    d = _cluster0()
    assert d.promotion_type == "SOFT"
    # Structural reason it is not HARD: governance capped below 0.80.
    assert d.governance < 0.80


def test_weak_cluster_is_observe():
    val = _result(
        "Weak_Validation",
        strength=0.62, support=30, independence=3,
        keywords=["json", "schema", "validate"],
    )
    rec = _result(
        "Weak_Recovery",
        strength=0.58, support=20, independence=3,
        keywords=["fallback", "recovery", "repair"],
    )
    _, decisions = _evaluate([val, rec])
    assert len(decisions) == 1
    assert decisions[0].promotion_type == "OBSERVE"


def test_very_weak_singleton_is_reject():
    # strength>=0.5 but independence=1 -> WATCH node, tiny support -> REJECT
    watch = _result(
        "Lonely_Pattern",
        strength=0.50, support=5, independence=1,
        keywords=["join", "outcome"],
    )
    _, decisions = _evaluate([watch])
    assert len(decisions) == 1
    assert decisions[0].promotion_type == "REJECT"


def test_rationale_never_empty():
    for results in ([JSON, CONFIG, RETRY], [JSON]):
        _, decisions = _evaluate(results)
        for d in decisions:
            assert d.rationale
            assert all(isinstance(line, str) and line for line in d.rationale)


def test_required_actions_are_type_specific_and_role_aware():
    d = _cluster0()
    assert d.promotion_type == "SOFT"
    joined = " ".join(d.required_actions).lower()
    assert "soft_gate" in joined
    # cluster contains a FAULT_TOLERANCE role -> latency side-effect action present
    assert "latency" in joined

    # An OBSERVE decision must not ask to route through soft_gate enforcement.
    val = _result("V", strength=0.62, support=30, independence=3,
                  keywords=["json", "schema", "validate"])
    rec = _result("R", strength=0.58, support=20, independence=3,
                  keywords=["fallback", "recovery", "repair"])
    _, obs = _evaluate([val, rec])
    assert obs[0].promotion_type == "OBSERVE"
    assert any("log" in a.lower() for a in obs[0].required_actions)


def test_empty_network_does_not_crash():
    network = PatternNetwork(nodes=[], edges=[], clusters=[], summary={})
    decisions = PromotionDecisionEngine().evaluate(network)
    assert decisions == []


def test_classifier_emits_hard_when_all_gates_pass():
    t = classify_promotion_type(
        confidence=0.90, impact=0.80, governance=0.85, risk=0.10, final_score=0.88
    )
    assert t == "HARD"
    # Drop governance below the gate -> downgrades to SOFT.
    t2 = classify_promotion_type(
        confidence=0.90, impact=0.80, governance=0.70, risk=0.10, final_score=0.88
    )
    assert t2 == "SOFT"
