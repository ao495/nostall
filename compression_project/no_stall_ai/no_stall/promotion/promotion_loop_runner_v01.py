"""
promotion_loop_runner_v01.py
Phase 5 - Stage 6: Promotion Loop Runner & SOFT-STABLE Lifecycle.

Stage 5 closed the loop (Outcome -> governance unlock) and surfaced a key finding:
even after governance unlocks (0.70 -> 0.85), cluster_00 does NOT reach HARD,
because HARD is double-locked (governance >= 0.80 AND final_score >= 0.85) and
cluster_00's final_score structurally tops out near 0.805.

Design decision (v0.1): this is NOT a bug and NOT a reason to lower thresholds.
It is a missing *lifecycle representation*. So Stage 6 changes NO Stage 3 weight
or threshold. Instead it:

  1. Re-evaluates a PromotionDecision using the Stage 5 projected_governance.
  2. Assigns a lifecycle_status that can express the in-between state where a
     candidate is observed-stable yet not auto-enforceable:

        CANDIDATE      -> not yet observed (INSUFFICIENT outcomes)
        WATCHING       -> observed, intermittent (WATCH)
        STABLE_SOFT    -> observed-stable, governance unlocked, still SOFT
                          (trustworthy for warn/recommendation/preflight, NOT
                           auto-enforced)  <-- cluster_00 lands here
        HARD_ELIGIBLE  -> meets the operational HARD gate, awaiting authority
        HARD_APPROVED  -> HARD_ELIGIBLE + explicit policy + manual review
        DEGRADED       -> observed instability

HARD is treated as an EXECUTION-AUTHORITY change, not merely a high score, so it
is split: HARD_ELIGIBLE is reachable automatically; HARD_APPROVED requires
explicit_hard_policy_allowed AND manual_review_passed (both default False).
Nothing auto-enforces.

    promotion_type   stays the Stage 3 vocabulary (HARD/SOFT/OBSERVE/REJECT)
    lifecycle_status is the richer Stage 6 state layered on top

Run as a script:
    python no_stall/promotion/promotion_loop_runner_v01.py \
        --decisions reports/promotion_decision_v01.json \
        --stability reports/stability_monitor_v01.json \
        --out reports/promotion_loop_runner_v01.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.promotion.promotion_decision_v01 import (
    PromotionDecision,
    classify_promotion_type,
    W_CONFIDENCE,
    W_FREQUENCY,
    W_IMPACT,
    W_GOVERNANCE,
    W_RISK,
)
from no_stall.promotion.stability_monitor_v01 import StabilityAssessment


# ============================================================================
# 1. LIFECYCLE GATES (operational HARD path - SEPARATE from Stage 3 thresholds)
# ============================================================================
#
# These do NOT modify Stage 3. They are the operational gate for changing
# execution authority, intentionally a touch lower than Stage 3's HARD final
# (0.85) so a stable candidate can become HARD_ELIGIBLE before promotion_type
# itself flips - but still cannot self-approve enforcement.

HARD_ELIGIBLE_MIN_FINAL = 0.80
HARD_ELIGIBLE_MAX_RISK = 0.15
HARD_ELIGIBLE_MAX_REGRESSION = 0.0


LIFECYCLE_STATES = (
    "CANDIDATE",
    "WATCHING",
    "STABLE_SOFT",
    "HARD_ELIGIBLE",
    "HARD_APPROVED",
    "DEGRADED",
)


# ============================================================================
# 2. DATA MODEL
# ============================================================================


@dataclass(frozen=True)
class LifecycleResult:
    decision_id: str
    cluster_id: str
    promotion_type: str                 # re-evaluated (Stage 3 vocabulary)
    lifecycle_status: str               # Stage 6 lifecycle state
    initial_governance: float
    projected_governance: float
    final_score_initial: float
    final_score_reevaluated: float
    governance_unlocked: bool
    hard_eligible: bool
    hard_approved: bool
    stability_status: str
    rationale: List[str] = field(default_factory=list)
    next_actions: List[str] = field(default_factory=list)


# ============================================================================
# 3. RE-EVALUATION (reuses Stage 3 weights; changes only governance input)
# ============================================================================


def _recompute_final(decision: PromotionDecision, governance: float) -> float:
    raw = (
        W_CONFIDENCE * decision.confidence
        + W_FREQUENCY * decision.frequency
        + W_IMPACT * decision.impact
        + W_GOVERNANCE * governance
        - W_RISK * decision.risk
    )
    return round(max(0.0, min(1.0, raw)), 4)


# ============================================================================
# 4. LIFECYCLE CLASSIFICATION
# ============================================================================


def _hard_eligible(
    *,
    governance_unlocked: bool,
    final_score: float,
    risk: float,
    regression_rate: float,
) -> bool:
    return (
        governance_unlocked
        and final_score >= HARD_ELIGIBLE_MIN_FINAL
        and risk <= HARD_ELIGIBLE_MAX_RISK
        and regression_rate <= HARD_ELIGIBLE_MAX_REGRESSION
    )


def _lifecycle_status(
    *,
    stability_status: str,
    hard_eligible: bool,
    hard_approved: bool,
) -> str:
    if stability_status == "INSUFFICIENT":
        return "CANDIDATE"
    if stability_status == "DEGRADED":
        return "DEGRADED"
    if stability_status == "WATCH":
        return "WATCHING"
    # STABLE
    if hard_approved:
        return "HARD_APPROVED"
    if hard_eligible:
        return "HARD_ELIGIBLE"
    return "STABLE_SOFT"


# ============================================================================
# 5. RATIONALE & NEXT ACTIONS
# ============================================================================


def _rationale(
    decision: PromotionDecision,
    assessment: StabilityAssessment,
    *,
    final_reeval: float,
    lifecycle: str,
    hard_eligible: bool,
) -> List[str]:
    lines = [
        f"{decision.cluster_id}: promotion_type={decision.promotion_type}, "
        f"stability={assessment.stability_status} -> lifecycle={lifecycle}",
        f"governance {decision.governance:.2f} -> {assessment.projected_governance:.2f} "
        f"(unlocked={assessment.governance_unlocked})",
        f"final_score {decision.final_score:.3f} -> {final_reeval:.3f} "
        "(re-evaluated with projected governance)",
    ]
    if lifecycle == "STABLE_SOFT":
        lines.append(
            "observed-stable and governance-unlocked, but final_score below "
            f"HARD_ELIGIBLE floor ({HARD_ELIGIBLE_MIN_FINAL:.2f}); trustworthy for "
            "warn/recommendation/preflight, NOT auto-enforced."
        )
    elif lifecycle == "HARD_ELIGIBLE":
        lines.append(
            "meets operational HARD gate; requires explicit_hard_policy + "
            "manual review before HARD_APPROVED. No auto-enforcement."
        )
    elif lifecycle == "CANDIDATE":
        lines.append("not yet observed enough; governance ceiling stays locked.")
    return lines


def _next_actions(lifecycle: str) -> List[str]:
    if lifecycle == "CANDIDATE":
        return [
            "Continue SOFT routing via soft_gate",
            "Collect post-promotion outcome records",
        ]
    if lifecycle == "WATCHING":
        return [
            "Continue SOFT routing; do not unlock governance",
            "Investigate intermittent warnings before further promotion",
        ]
    if lifecycle == "STABLE_SOFT":
        return [
            "Trust for warn/recommendation/preflight suggestion",
            "Do NOT auto-enforce (remains SOFT by final_score ceiling)",
            "Seek additional confidence/impact evidence to reach HARD_ELIGIBLE",
        ]
    if lifecycle == "HARD_ELIGIBLE":
        return [
            "Hold for explicit hard-promotion policy + manual review",
            "Do not enforce until HARD_APPROVED",
        ]
    if lifecycle == "HARD_APPROVED":
        return [
            "Promote to HARD enforcement via soft_gate (WARN-BLOCK mode)",
            "Preserve rollback path and continuous regression monitoring",
        ]
    # DEGRADED
    return [
        "Lower governance; do not promote",
        "Review rule conditions; consider retiring the candidate",
    ]


# ============================================================================
# 6. RUNNER
# ============================================================================


class PromotionLoopRunnerV01:
    """Joins a Stage 3 decision with its Stage 5 assessment and finalizes the
    lifecycle status. Does NOT alter Stage 3 weights or thresholds."""

    def run(
        self,
        decision: PromotionDecision,
        assessment: StabilityAssessment,
        *,
        explicit_hard_policy_allowed: bool = False,
        manual_review_passed: bool = False,
    ) -> LifecycleResult:
        projected_gov = assessment.projected_governance
        final_reeval = _recompute_final(decision, projected_gov)

        # Re-run Stage 3's pure classifier with the updated governance.
        promotion_type = classify_promotion_type(
            confidence=decision.confidence,
            impact=decision.impact,
            governance=projected_gov,
            risk=decision.risk,
            final_score=final_reeval,
        )

        hard_eligible = _hard_eligible(
            governance_unlocked=assessment.governance_unlocked,
            final_score=final_reeval,
            risk=decision.risk,
            regression_rate=assessment.regression_rate,
        )
        hard_approved = (
            hard_eligible
            and explicit_hard_policy_allowed
            and manual_review_passed
        )

        lifecycle = _lifecycle_status(
            stability_status=assessment.stability_status,
            hard_eligible=hard_eligible,
            hard_approved=hard_approved,
        )

        return LifecycleResult(
            decision_id=decision.decision_id,
            cluster_id=decision.cluster_id,
            promotion_type=promotion_type,
            lifecycle_status=lifecycle,
            initial_governance=round(decision.governance, 4),
            projected_governance=round(projected_gov, 4),
            final_score_initial=round(decision.final_score, 4),
            final_score_reevaluated=final_reeval,
            governance_unlocked=assessment.governance_unlocked,
            hard_eligible=hard_eligible,
            hard_approved=hard_approved,
            stability_status=assessment.stability_status,
            rationale=_rationale(
                decision, assessment,
                final_reeval=final_reeval,
                lifecycle=lifecycle,
                hard_eligible=hard_eligible,
            ),
            next_actions=_next_actions(lifecycle),
        )


# ============================================================================
# 7. SERIALIZATION / CLI
# ============================================================================


def results_to_dict(results: List[LifecycleResult]) -> Dict[str, Any]:
    dist: Dict[str, int] = {}
    for r in results:
        dist[r.lifecycle_status] = dist.get(r.lifecycle_status, 0) + 1
    return {
        "version": "promotion_loop_runner_v01",
        "num_results": len(results),
        "lifecycle_distribution": dist,
        "any_hard_approved": any(r.hard_approved for r in results),
        "results": [asdict(r) for r in results],
    }


def _decisions_from_report(report: Dict[str, Any]) -> Dict[str, PromotionDecision]:
    out: Dict[str, PromotionDecision] = {}
    for item in report.get("decisions", []):
        d = PromotionDecision(**item)
        out[d.decision_id] = d
    return out


def _assessments_from_report(report: Dict[str, Any]) -> Dict[str, StabilityAssessment]:
    out: Dict[str, StabilityAssessment] = {}
    for item in report.get("assessments", []):
        a = StabilityAssessment(**item)
        out[a.decision_id] = a
    return out


def build_loop_report(
    decisions_report_path: str | Path,
    stability_report_path: str | Path,
    *,
    explicit_hard_policy_allowed: bool = False,
    manual_review_passed: bool = False,
) -> Dict[str, Any]:
    d_report = json.loads(Path(decisions_report_path).read_text(encoding="utf-8"))
    s_report = json.loads(Path(stability_report_path).read_text(encoding="utf-8"))
    decisions = _decisions_from_report(d_report)
    assessments = _assessments_from_report(s_report)

    runner = PromotionLoopRunnerV01()
    results: List[LifecycleResult] = []
    for decision_id, decision in decisions.items():
        assessment = assessments.get(decision_id)
        if assessment is None:
            continue
        results.append(runner.run(
            decision, assessment,
            explicit_hard_policy_allowed=explicit_hard_policy_allowed,
            manual_review_passed=manual_review_passed,
        ))

    out = results_to_dict(results)
    out["decisions_report"] = str(decisions_report_path)
    out["stability_report"] = str(stability_report_path)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5 Stage 6: Promotion Loop Runner & Lifecycle"
    )
    parser.add_argument(
        "--decisions", default="reports/promotion_decision_v01.json",
        help="Stage 3 promotion decision report",
    )
    parser.add_argument(
        "--stability", default="reports/stability_monitor_v01.json",
        help="Stage 5 stability monitor report",
    )
    parser.add_argument(
        "--allow-hard-policy", action="store_true",
        help="Set explicit_hard_policy_allowed (default off)",
    )
    parser.add_argument(
        "--manual-review-passed", action="store_true",
        help="Set manual_review_passed (default off)",
    )
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    report = build_loop_report(
        args.decisions, args.stability,
        explicit_hard_policy_allowed=args.allow_hard_policy,
        manual_review_passed=args.manual_review_passed,
    )

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"Results: {report['num_results']} "
        f"({report['lifecycle_distribution']}) "
        f"any_hard_approved={report['any_hard_approved']}"
    )
    print("-" * 64)
    for r in report["results"]:
        print(
            f"[{r['lifecycle_status']:<14}] {r['cluster_id']} "
            f"promotion={r['promotion_type']:<6} "
            f"gov {r['initial_governance']:.2f}->{r['projected_governance']:.2f} "
            f"final {r['final_score_initial']:.3f}->{r['final_score_reevaluated']:.3f} "
            f"hard_eligible={r['hard_eligible']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
