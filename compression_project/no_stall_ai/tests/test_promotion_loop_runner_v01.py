"""
Tests for Phase 5 Stage 6: Promotion Loop Runner & SOFT-STABLE Lifecycle.

The Stage 6 thesis: represent the observed-but-not-enforceable state WITHOUT
touching Stage 3 thresholds/weights, and split HARD into HARD_ELIGIBLE
(automatic) vs HARD_APPROVED (explicit policy + manual review).

  1. INSUFFICIENT stability -> CANDIDATE
  2. cluster_00 STABLE + unlocked but final<0.80 -> STABLE_SOFT (promotion stays SOFT)
  3. STABLE_SOFT is not hard_eligible
  4. WATCH stability -> WATCHING
  5. DEGRADED stability -> DEGRADED
  6. strong decision meeting the gate -> HARD_ELIGIBLE
  7. HARD_ELIGIBLE without policy -> not HARD_APPROVED
  8. HARD_ELIGIBLE + policy + manual review -> HARD_APPROVED
  9. policy flags cannot force HARD when not hard_eligible (cluster_00)
 10. projected_governance changes the re-evaluated final_score
 11. Stage 3 thresholds/weights are unchanged (regression guard)
 12. rationale never empty; next_actions lifecycle-specific
 13. report builder joins decisions + assessments by decision_id
"""

import json
from pathlib import Path

import pytest

from no_stall.promotion.promotion_decision_v01 import (
    PromotionDecision,
    HARD_MIN_FINAL,
    HARD_MIN_GOVERNANCE,
    W_CONFIDENCE,
    W_GOVERNANCE,
)
from no_stall.promotion.stability_monitor_v01 import StabilityAssessment
from no_stall.promotion.promotion_loop_runner_v01 import (
    PromotionLoopRunnerV01,
    LifecycleResult,
    build_loop_report,
    HARD_ELIGIBLE_MIN_FINAL,
)


def _decision(
    *,
    confidence=0.877, frequency=1.0, impact=0.865,
    governance=0.70, risk=0.10, final_score=0.775,
    promotion_type="SOFT", cluster_id="cluster_00",
) -> PromotionDecision:
    return PromotionDecision(
        decision_id=f"promotion_{cluster_id}",
        cluster_id=cluster_id,
        source_theme="VALIDATION",
        promotion_type=promotion_type,
        confidence=confidence, frequency=frequency, impact=impact,
        governance=governance, risk=risk, final_score=final_score,
        rationale=["decision"], required_actions=["act"],
    )


def _assessment(
    *,
    status="STABLE", unlocked=True, projected_governance=0.85,
    regression_rate=0.0, cluster_id="cluster_00",
) -> StabilityAssessment:
    return StabilityAssessment(
        decision_id=f"promotion_{cluster_id}",
        cluster_id=cluster_id,
        stability_status=status,
        governance_delta=0.15 if status == "STABLE" else 0.0,
        governance_unlocked=unlocked,
        projected_governance=projected_governance,
        stability_score=0.9,
        environment_dependency=0.33,
        participant_concentration=0.34,
        self_destruction_risk=0.0,
        regression_rate=regression_rate,
        latency_risk=0.0,
        outcome_count=12,
        rationale=["assess"],
        required_actions=["act"],
    )


RUNNER = PromotionLoopRunnerV01()


def test_insufficient_is_candidate():
    a = _assessment(status="INSUFFICIENT", unlocked=False, projected_governance=0.70)
    r = RUNNER.run(_decision(), a)
    assert r.lifecycle_status == "CANDIDATE"


def test_cluster00_stable_unlocked_is_stable_soft():
    r = RUNNER.run(_decision(), _assessment())
    assert r.lifecycle_status == "STABLE_SOFT"
    assert r.promotion_type == "SOFT"               # promotion vocabulary unchanged
    assert r.governance_unlocked is True
    assert r.projected_governance == pytest.approx(0.85)
    # re-evaluated final rises but stays under the HARD_ELIGIBLE floor.
    assert r.final_score_reevaluated > r.final_score_initial
    assert r.final_score_reevaluated < HARD_ELIGIBLE_MIN_FINAL


def test_stable_soft_is_not_hard_eligible():
    r = RUNNER.run(_decision(), _assessment())
    assert r.hard_eligible is False
    assert r.hard_approved is False


def test_watch_is_watching():
    r = RUNNER.run(_decision(), _assessment(status="WATCH", unlocked=False,
                                            projected_governance=0.70))
    assert r.lifecycle_status == "WATCHING"


def test_degraded_is_degraded():
    r = RUNNER.run(_decision(), _assessment(status="DEGRADED", unlocked=False,
                                            projected_governance=0.60,
                                            regression_rate=0.4))
    assert r.lifecycle_status == "DEGRADED"


def _strong_decision():
    # final at projected gov 0.85: 0.35*0.95+0.20*1.0+0.20*0.90+0.15*0.85-0.10*0.10 = 0.83
    return _decision(confidence=0.95, impact=0.90, risk=0.10, final_score=0.80,
                     cluster_id="cluster_strong")


def test_strong_decision_is_hard_eligible():
    a = _assessment(cluster_id="cluster_strong")  # STABLE, unlocked, gov 0.85, reg 0
    r = RUNNER.run(_strong_decision(), a)
    assert r.final_score_reevaluated >= HARD_ELIGIBLE_MIN_FINAL
    assert r.hard_eligible is True
    assert r.lifecycle_status == "HARD_ELIGIBLE"


def test_hard_eligible_without_policy_is_not_approved():
    a = _assessment(cluster_id="cluster_strong")
    r = RUNNER.run(_strong_decision(), a)
    assert r.hard_eligible is True
    assert r.hard_approved is False
    assert r.lifecycle_status == "HARD_ELIGIBLE"


def test_hard_approved_requires_policy_and_review():
    a = _assessment(cluster_id="cluster_strong")
    r = RUNNER.run(
        _strong_decision(), a,
        explicit_hard_policy_allowed=True,
        manual_review_passed=True,
    )
    assert r.hard_approved is True
    assert r.lifecycle_status == "HARD_APPROVED"


def test_policy_cannot_force_hard_when_not_eligible():
    # cluster_00 is not hard_eligible; policy flags must not promote it.
    r = RUNNER.run(
        _decision(), _assessment(),
        explicit_hard_policy_allowed=True,
        manual_review_passed=True,
    )
    assert r.hard_eligible is False
    assert r.hard_approved is False
    assert r.lifecycle_status == "STABLE_SOFT"


def test_projected_governance_changes_reevaluated_final():
    locked = RUNNER.run(_decision(), _assessment(status="INSUFFICIENT",
                                                 unlocked=False,
                                                 projected_governance=0.70))
    unlocked = RUNNER.run(_decision(), _assessment())  # projected 0.85
    expected_delta = W_GOVERNANCE * (0.85 - 0.70)
    assert unlocked.final_score_reevaluated == pytest.approx(
        locked.final_score_reevaluated + expected_delta, abs=1e-3
    )


def test_stage3_thresholds_unchanged():
    # Stage 6 must not have altered Stage 3 constants.
    assert HARD_MIN_FINAL == 0.85
    assert HARD_MIN_GOVERNANCE == 0.80
    assert W_CONFIDENCE == 0.35
    # And the lifecycle floor is intentionally lower than the promotion HARD floor.
    assert HARD_ELIGIBLE_MIN_FINAL < HARD_MIN_FINAL


def test_rationale_and_actions():
    r = RUNNER.run(_decision(), _assessment())
    assert r.rationale and all(isinstance(s, str) and s for s in r.rationale)
    joined = " ".join(r.next_actions).lower()
    assert "do not auto-enforce" in joined or "not" in joined  # STABLE_SOFT guidance


def test_build_loop_report_joins_by_id(tmp_path: Path):
    decisions = {
        "version": "promotion_decision_v01",
        "decisions": [{
            "decision_id": "promotion_cluster_00", "cluster_id": "cluster_00",
            "source_theme": "VALIDATION", "promotion_type": "SOFT",
            "confidence": 0.877, "frequency": 1.0, "impact": 0.865,
            "governance": 0.70, "risk": 0.10, "final_score": 0.775,
            "rationale": ["d"], "required_actions": ["a"],
        }],
    }
    stability = {
        "version": "stability_monitor_v01",
        "assessments": [{
            "decision_id": "promotion_cluster_00", "cluster_id": "cluster_00",
            "stability_status": "STABLE", "governance_delta": 0.15,
            "governance_unlocked": True, "projected_governance": 0.85,
            "stability_score": 0.9, "environment_dependency": 0.33,
            "participant_concentration": 0.34, "self_destruction_risk": 0.0,
            "regression_rate": 0.0, "latency_risk": 0.0, "outcome_count": 12,
            "rationale": ["a"], "required_actions": ["x"],
        }],
    }
    dpath = tmp_path / "decisions.json"
    spath = tmp_path / "stability.json"
    dpath.write_text(json.dumps(decisions), encoding="utf-8")
    spath.write_text(json.dumps(stability), encoding="utf-8")

    report = build_loop_report(dpath, spath)
    assert report["version"] == "promotion_loop_runner_v01"
    assert report["num_results"] == 1
    assert report["results"][0]["lifecycle_status"] == "STABLE_SOFT"
    assert report["any_hard_approved"] is False
