"""
stability_monitor_v01.py
Phase 5 - Stage 5: Stability Monitoring (closes the loop).

Stages 1-4 form a one-way pipeline:
    Evidence -> Network -> Decision -> SoftGate
Stage 5 closes it into a learning loop:
    ... -> SoftGate -> Outcome -> Governance update

This is the ONLY path that lifts the governance ceiling that Stage 3 deliberately
imposed (GOVERNANCE_UNVALIDATED_CEILING = 0.70). A SOFT/WATCH candidate cannot
become HARD on confidence alone - it must be *observed* to stay stable in real
operation. That turns promotion from "strong, therefore promote" into
"strong AND observed not to break, therefore promote".

It operationalizes Phase 4's Pattern D lesson ("the stronger the rule, the more
brittle"): three instability factors are monitored -
    environment_dependency    (works only in some environments)
    participant_concentration  (relies on a few data sources / roles)
    self_destruction_risk      (the rule's own success erodes its premise:
                                retry inflation, latency creep, excessive HOLD)

Conservative by design: with no outcomes yet, the verdict is INSUFFICIENT and
governance stays locked. That is correct behavior, not a failure - the loop must
refuse to open the HARD gate until evidence of stability exists.

Responsibility boundary: this module is self-contained. Integration with
phase7c_trust_evaluator_v01 (Decay Factor / Degradation Signals) is intentionally
deferred to keep Stage 5 testable in isolation.

Run as a script:
    python no_stall/promotion/stability_monitor_v01.py \
        --in reports/promotion_decision_v01.json \
        --outcomes path/to/outcomes.jsonl \
        --out reports/stability_monitor_v01.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.promotion.promotion_decision_v01 import (
    PromotionDecision,
    GOVERNANCE_UNVALIDATED_CEILING,
    HARD_MIN_GOVERNANCE,
)


# ============================================================================
# 1. DATA MODEL
# ============================================================================


@dataclass(frozen=True)
class PostPromotionOutcome:
    outcome_id: str
    decision_id: str
    cluster_id: str
    timestamp: str
    result: str                        # success / warning / regression / failure
    latency_ms: Optional[int] = None
    environment: Optional[str] = None
    participant_id: Optional[str] = None
    signals: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class StabilityAssessment:
    decision_id: str
    cluster_id: str
    stability_status: str              # STABLE / WATCH / DEGRADED / INSUFFICIENT
    governance_delta: float
    governance_unlocked: bool
    projected_governance: float        # governance after applying delta (gated)
    stability_score: float
    environment_dependency: float
    participant_concentration: float
    self_destruction_risk: float
    regression_rate: float
    latency_risk: float
    outcome_count: int
    rationale: List[str] = field(default_factory=list)
    required_actions: List[str] = field(default_factory=list)


# ============================================================================
# 2. CONSTANTS
# ============================================================================

MIN_OUTCOMES_FOR_ASSESSMENT = 5
MIN_OUTCOMES_FOR_UNLOCK = 10

# STABLE gates.
STABLE_MAX_REGRESSION = 0.05
STABLE_MAX_LATENCY_RISK = 0.20
STABLE_MAX_ENV_DEPENDENCY = 0.40
STABLE_MAX_PARTICIPANT_CONCENTRATION = 0.50
STABLE_MAX_SELF_DESTRUCT = 0.20

# WATCH gates.
WATCH_MAX_REGRESSION = 0.15
WATCH_MAX_SELF_DESTRUCT = 0.35

# Unlock gates (stricter than STABLE).
UNLOCK_MAX_SELF_DESTRUCT = 0.15

# Governance update.
GOV_DELTA_STABLE = 0.15
GOV_DELTA_DEGRADED = -0.10
GOV_CEILING_LOCKED = GOVERNANCE_UNVALIDATED_CEILING   # 0.70
GOV_MAX = 0.90

# Signal / latency detection.
ADVERSE_RESULTS = frozenset({"regression", "failure"})
SELF_DESTRUCT_KEYWORDS = ("retry", "latency", "hold", "degrad", "destruct", "loop", "backoff")
LATENCY_THRESHOLD_MS = 1000
LATENCY_FOCUS_MULTIPLIER = 1.5
UNKNOWN_BUCKET = "unknown"

# Monitoring-intent signals (e.g. Stage 7's "monitor_retry_backoff_latency",
# "watch_trust_confidence") mean "keep an eye on this", NOT "this degraded".
# They must not be misread as instability, even though they contain words like
# "latency"/"retry". Only OBSERVED degradation signals count.
BENIGN_SIGNAL_PREFIXES = ("monitor_", "watch_", "soft_gate_", "non_interference")


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def _is_benign_signal(signal: str) -> bool:
    return signal.lower().startswith(BENIGN_SIGNAL_PREFIXES)


# ============================================================================
# 3. FACTOR COMPUTATIONS
# ============================================================================


def _latency_focus(decision: PromotionDecision) -> bool:
    """A decision derived from a FAULT_TOLERANCE role watches latency closely."""
    if decision.source_theme == "FAULT_TOLERANCE":
        return True
    return any("latency" in a.lower() for a in decision.required_actions)


def _max_share(values: Sequence[Optional[str]]) -> float:
    """Concentration = largest single-bucket share. Missing -> 'unknown' bucket,
    so a total lack of diversity reads as MAXIMALLY concentrated (conservative)."""
    if not values:
        return 0.0
    counts: Dict[str, int] = {}
    for v in values:
        key = v if v else UNKNOWN_BUCKET
        counts[key] = counts.get(key, 0) + 1
    return max(counts.values()) / len(values)


def _regression_rate(outcomes: Sequence[PostPromotionOutcome]) -> float:
    if not outcomes:
        return 0.0
    adverse = sum(1 for o in outcomes if o.result in ADVERSE_RESULTS)
    return adverse / len(outcomes)


def _latency_flag(o: PostPromotionOutcome) -> bool:
    if o.latency_ms is not None and o.latency_ms > LATENCY_THRESHOLD_MS:
        return True
    return any(
        "latency" in s.lower() and not _is_benign_signal(s)
        for s in o.signals
    )


def _latency_risk(
    outcomes: Sequence[PostPromotionOutcome], latency_focus: bool
) -> float:
    if not outcomes:
        return 0.0
    fraction = sum(1 for o in outcomes if _latency_flag(o)) / len(outcomes)
    multiplier = LATENCY_FOCUS_MULTIPLIER if latency_focus else 1.0
    return _clamp(fraction * multiplier)


def _self_destruct_signal_fraction(outcomes: Sequence[PostPromotionOutcome]) -> float:
    if not outcomes:
        return 0.0
    def flagged(o: PostPromotionOutcome) -> bool:
        # Only OBSERVED degradation signals count; monitoring-intent signals
        # (monitor_*/watch_*) are excluded even if they mention retry/latency.
        degradation = [s for s in o.signals if not _is_benign_signal(s)]
        joined = " ".join(degradation).lower()
        return any(k in joined for k in SELF_DESTRUCT_KEYWORDS)
    return sum(1 for o in outcomes if flagged(o)) / len(outcomes)


def _self_destruction_risk(
    outcomes: Sequence[PostPromotionOutcome], latency_risk: float
) -> float:
    sd_signal = _self_destruct_signal_fraction(outcomes)
    return _clamp(0.6 * sd_signal + 0.4 * latency_risk)


def _stability_score(
    *,
    regression_rate: float,
    latency_risk: float,
    self_destruction_risk: float,
    environment_dependency: float,
    participant_concentration: float,
) -> float:
    return _clamp(
        1.0
        - 0.30 * regression_rate
        - 0.20 * latency_risk
        - 0.20 * self_destruction_risk
        - 0.15 * environment_dependency
        - 0.15 * participant_concentration
    )


# ============================================================================
# 4. STATUS & GOVERNANCE
# ============================================================================


def _classify_status(
    *,
    outcome_count: int,
    regression_rate: float,
    latency_risk: float,
    environment_dependency: float,
    participant_concentration: float,
    self_destruction_risk: float,
) -> str:
    if outcome_count < MIN_OUTCOMES_FOR_ASSESSMENT:
        return "INSUFFICIENT"
    if (
        regression_rate <= STABLE_MAX_REGRESSION
        and latency_risk <= STABLE_MAX_LATENCY_RISK
        and environment_dependency <= STABLE_MAX_ENV_DEPENDENCY
        and participant_concentration <= STABLE_MAX_PARTICIPANT_CONCENTRATION
        and self_destruction_risk <= STABLE_MAX_SELF_DESTRUCT
    ):
        return "STABLE"
    if (
        regression_rate <= WATCH_MAX_REGRESSION
        and self_destruction_risk <= WATCH_MAX_SELF_DESTRUCT
    ):
        return "WATCH"
    return "DEGRADED"


def _governance_unlocked(
    *,
    status: str,
    outcome_count: int,
    regression_rate: float,
    self_destruction_risk: float,
) -> bool:
    return (
        status == "STABLE"
        and outcome_count >= MIN_OUTCOMES_FOR_UNLOCK
        and regression_rate == 0.0
        and self_destruction_risk <= UNLOCK_MAX_SELF_DESTRUCT
    )


def _governance_delta(status: str) -> float:
    if status == "STABLE":
        return GOV_DELTA_STABLE
    if status == "DEGRADED":
        return GOV_DELTA_DEGRADED
    return 0.0


def _projected_governance(
    base_governance: float, delta: float, unlocked: bool
) -> float:
    """The ceiling only lifts when unlocked. A negative delta (DEGRADED) always
    applies, so trust can drop even while the ceiling stays closed."""
    raw = base_governance + delta
    ceiling = GOV_MAX if unlocked else GOV_CEILING_LOCKED
    return round(_clamp(min(ceiling, raw)), 4)


# ============================================================================
# 5. RATIONALE & ACTIONS
# ============================================================================


def _rationale(
    decision: PromotionDecision,
    status: str,
    *,
    outcome_count: int,
    regression_rate: float,
    latency_risk: float,
    environment_dependency: float,
    participant_concentration: float,
    self_destruction_risk: float,
    unlocked: bool,
    projected_governance: float,
) -> List[str]:
    lines = [
        f"{decision.cluster_id}: {outcome_count} post-promotion outcomes -> {status}",
        f"regression_rate={regression_rate:.3f}, latency_risk={latency_risk:.3f}, "
        f"self_destruction_risk={self_destruction_risk:.3f}",
        f"environment_dependency={environment_dependency:.3f}, "
        f"participant_concentration={participant_concentration:.3f}",
    ]
    if outcome_count < MIN_OUTCOMES_FOR_ASSESSMENT:
        lines.append(
            f"insufficient observation (need >= {MIN_OUTCOMES_FOR_ASSESSMENT}); "
            "governance ceiling stays locked."
        )
    if unlocked:
        lines.append(
            f"governance UNLOCKED -> {projected_governance:.2f} "
            f"(>= {HARD_MIN_GOVERNANCE:.2f}); HARD re-evaluation now permitted."
        )
    else:
        lines.append(
            f"governance stays capped at {GOV_CEILING_LOCKED:.2f}; HARD not permitted."
        )
    return lines


def _required_actions(
    decision: PromotionDecision, status: str, unlocked: bool
) -> List[str]:
    latency = _latency_focus(decision)

    if status == "INSUFFICIENT":
        actions = [
            "Collect post-promotion outcome records",
            f"Reassess after minimum observation window (>= {MIN_OUTCOMES_FOR_ASSESSMENT} outcomes)",
        ]
        if latency:
            actions.insert(1, "Monitor retry/backoff latency side effects")
        return actions

    if status == "STABLE":
        if unlocked:
            return [
                "Governance unlocked: re-run Stage 3 promotion decision for possible HARD",
                "Maintain continuous regression monitoring after promotion",
            ]
        return [
            "Stable so far; continue SOFT observation",
            f"Hold until unlock threshold (>= {MIN_OUTCOMES_FOR_UNLOCK} outcomes, zero regression)",
        ]

    if status == "WATCH":
        actions = [
            "Continue SOFT routing (do not unlock governance)",
            "Investigate intermittent warnings before further promotion",
        ]
        if latency:
            actions.append("Watch retry/backoff latency trend closely")
        return actions

    # DEGRADED
    return [
        "Lower governance; do not promote",
        "Review rule conditions; consider retiring the candidate",
        "Investigate regressions / latency degradation",
    ]


# ============================================================================
# 6. MONITOR
# ============================================================================


class StabilityMonitorV01:
    """Evaluates post-promotion stability and decides governance unlock."""

    def evaluate(
        self,
        decision: PromotionDecision,
        outcomes: Sequence[PostPromotionOutcome],
    ) -> StabilityAssessment:
        # Only outcomes that belong to this decision/cluster count.
        relevant = [
            o for o in outcomes
            if o.decision_id == decision.decision_id
            or o.cluster_id == decision.cluster_id
        ]
        n = len(relevant)
        latency_focus = _latency_focus(decision)

        regression_rate = _regression_rate(relevant)
        latency_risk = _latency_risk(relevant, latency_focus)
        self_destruction_risk = _self_destruction_risk(relevant, latency_risk)
        environment_dependency = _max_share([o.environment for o in relevant]) if n else 0.0
        participant_concentration = _max_share([o.participant_id for o in relevant]) if n else 0.0

        status = _classify_status(
            outcome_count=n,
            regression_rate=regression_rate,
            latency_risk=latency_risk,
            environment_dependency=environment_dependency,
            participant_concentration=participant_concentration,
            self_destruction_risk=self_destruction_risk,
        )
        unlocked = _governance_unlocked(
            status=status,
            outcome_count=n,
            regression_rate=regression_rate,
            self_destruction_risk=self_destruction_risk,
        )
        delta = _governance_delta(status)
        projected = _projected_governance(decision.governance, delta, unlocked)

        score = _stability_score(
            regression_rate=regression_rate,
            latency_risk=latency_risk,
            self_destruction_risk=self_destruction_risk,
            environment_dependency=environment_dependency,
            participant_concentration=participant_concentration,
        )

        return StabilityAssessment(
            decision_id=decision.decision_id,
            cluster_id=decision.cluster_id,
            stability_status=status,
            governance_delta=round(delta, 4),
            governance_unlocked=unlocked,
            projected_governance=projected,
            stability_score=round(score, 4),
            environment_dependency=round(environment_dependency, 4),
            participant_concentration=round(participant_concentration, 4),
            self_destruction_risk=round(self_destruction_risk, 4),
            regression_rate=round(regression_rate, 4),
            latency_risk=round(latency_risk, 4),
            outcome_count=n,
            rationale=_rationale(
                decision, status,
                outcome_count=n,
                regression_rate=regression_rate,
                latency_risk=latency_risk,
                environment_dependency=environment_dependency,
                participant_concentration=participant_concentration,
                self_destruction_risk=self_destruction_risk,
                unlocked=unlocked,
                projected_governance=projected,
            ),
            required_actions=_required_actions(decision, status, unlocked),
        )


# ============================================================================
# 7. SERIALIZATION / CLI
# ============================================================================


def assessments_to_dict(
    assessments: Sequence[StabilityAssessment],
) -> Dict[str, Any]:
    dist: Dict[str, int] = {}
    for a in assessments:
        dist[a.stability_status] = dist.get(a.stability_status, 0) + 1
    return {
        "version": "stability_monitor_v01",
        "num_assessments": len(assessments),
        "status_distribution": dist,
        "any_governance_unlocked": any(a.governance_unlocked for a in assessments),
        "assessments": [asdict(a) for a in assessments],
    }


def load_outcomes(path: str | Path) -> List[PostPromotionOutcome]:
    outcomes: List[PostPromotionOutcome] = []
    p = Path(path)
    if not p.exists():
        return outcomes
    with p.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            outcomes.append(PostPromotionOutcome(
                outcome_id=rec.get("outcome_id", ""),
                decision_id=rec.get("decision_id", ""),
                cluster_id=rec.get("cluster_id", ""),
                timestamp=rec.get("timestamp", ""),
                result=rec.get("result", "success"),
                latency_ms=rec.get("latency_ms"),
                environment=rec.get("environment"),
                participant_id=rec.get("participant_id"),
                signals=rec.get("signals", []) or [],
            ))
    return outcomes


def _decisions_from_report(report: Dict[str, Any]) -> List[PromotionDecision]:
    return [PromotionDecision(**item) for item in report.get("decisions", [])]


def build_stability_report(
    stage3_report_path: str | Path,
    outcomes_path: Optional[str | Path] = None,
) -> Dict[str, Any]:
    report = json.loads(Path(stage3_report_path).read_text(encoding="utf-8"))
    decisions = _decisions_from_report(report)
    outcomes = load_outcomes(outcomes_path) if outcomes_path else []

    monitor = StabilityMonitorV01()
    assessments = [monitor.evaluate(d, outcomes) for d in decisions]
    out = assessments_to_dict(assessments)
    out["source_report"] = str(stage3_report_path)
    out["outcomes_path"] = str(outcomes_path) if outcomes_path else None
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5 Stage 5: Stability Monitoring"
    )
    parser.add_argument(
        "--in", dest="in_path",
        default="reports/promotion_decision_v01.json",
        help="Stage 3 promotion decision report (input)",
    )
    parser.add_argument(
        "--outcomes", default=None,
        help="Optional JSONL of post-promotion outcome records",
    )
    parser.add_argument(
        "--out", default=None,
        help="Optional path to write the stability JSON report",
    )
    args = parser.parse_args(argv)

    report = build_stability_report(args.in_path, args.outcomes)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"Assessments: {report['num_assessments']} "
        f"({report['status_distribution']}) "
        f"any_unlocked={report['any_governance_unlocked']}"
    )
    print("-" * 60)
    for a in report["assessments"]:
        print(
            f"[{a['stability_status']:<12}] {a['cluster_id']} "
            f"outcomes={a['outcome_count']:>3} "
            f"score={a['stability_score']:.3f} "
            f"unlocked={a['governance_unlocked']} "
            f"gov->{a['projected_governance']:.2f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
