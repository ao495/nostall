"""
stage78_composable_runner_v01.py
Phase 5.1 - Stage 7+8 Composable Runner (WIRING + OBSERVATION only).

This runner makes the trust-decay execution path *observable* before Stage 9
persistence exists. It does NOT add intelligence; it only wires three FROZEN /
already-built parts together in the documented order:

    Stage 7 COLLECT  ->  Stage 8 OVERLAY  ->  Stage 5 EVALUATE
    (OutcomeCollector)  (TrustSignalIntegration)  (StabilityMonitor)

Strict non-responsibilities (kept OUT of this runner, on purpose):
    - no new HARD/SOFT/WATCH/HOLD judgment
    - no interpretation of what a degradation signal means
    - no cluster-strength recomputation
    - no lifecycle_status persistence (that is Stage 9)
    - no import of any concrete phase7c class

Like Stage 8, trust signals are accepted duck-typed: any object exposing the five
degradation booleans works (a real phase7c ``DegradationSignals`` or a stub), so
this runner is testable in isolation and stays decoupled from phase7c internals.

The collaborators are injectable (for test spies / future swaps) but default to the
real frozen components, so the common call is zero-config:

    Stage78ComposableRunnerV01().run(decision, outcomes, trust_signals)

Run as a script:
    python no_stall/promotion/stage78_composable_runner_v01.py \
        --in reports/promotion_decision_v01.json \
        --audit-log no_stall/soft_gate/audit/decision_output_audit.jsonl \
        --signals "pressure_increasing,timeout_rate_increasing" \
        --out reports/stage78_composable_runner_v01.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.promotion.promotion_decision_v01 import PromotionDecision
from no_stall.promotion.stability_monitor_v01 import (
    PostPromotionOutcome,
    StabilityAssessment,
    StabilityMonitorV01,
    _decisions_from_report,
)
from no_stall.promotion.outcome_collector_v01 import (
    OutcomeCollectorV01,
    _resolve_cluster,
    load_audit_log,
)
from no_stall.promotion.trust_signal_integration_v01 import (
    TrustSignalIntegrationV01,
    active_tokens,
)


# ============================================================================
# 1. RESULT MODEL (thin; carries the wiring trace, not new judgments)
# ============================================================================


@dataclass(frozen=True)
class Stage78RunResult:
    decision_id: str
    cluster_id: str
    original_outcomes: Tuple[PostPromotionOutcome, ...]
    enriched_outcomes: Tuple[PostPromotionOutcome, ...]
    evaluation: StabilityAssessment
    injected_tokens: Tuple[str, ...]
    overlay_applied: bool
    governance_unlocked: bool
    decay_factor: Optional[float] = None


# ============================================================================
# 2. RUNNER
# ============================================================================


def filter_labeled_records(records: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Keep only audit rows that name their own source cluster."""
    return [r for r in records if _resolve_cluster(r, None)]


class Stage78ComposableRunnerV01:
    """Composes Stage 7 COLLECT -> Stage 8 OVERLAY -> Stage 5 EVALUATE.

    WIRING + OBSERVATION only. No stability/lifecycle judgment of its own.
    """

    def __init__(
        self,
        *,
        collector: Optional[OutcomeCollectorV01] = None,
        integrator: Optional[TrustSignalIntegrationV01] = None,
        monitor: Optional[StabilityMonitorV01] = None,
    ) -> None:
        self.collector = collector or OutcomeCollectorV01()
        self.integrator = integrator or TrustSignalIntegrationV01()
        self.monitor = monitor or StabilityMonitorV01()

    def run(
        self,
        decision: PromotionDecision,
        outcomes: Sequence[PostPromotionOutcome],
        trust_signals: Any,
        *,
        enable_trust_overlay: bool = True,
        decay_factor: Optional[float] = None,
    ) -> Stage78RunResult:
        """OVERLAY then EVALUATE a batch of already-collected outcomes.

        With ``enable_trust_overlay=False`` the overlay is skipped entirely
        (true passthrough) - useful for A/B comparison of the same outcomes
        with and without trust decay applied.
        """
        original = tuple(outcomes)

        if enable_trust_overlay:
            tokens = tuple(active_tokens(trust_signals))
            enriched = tuple(
                self.integrator.enrich(
                    original, trust_signals, decay_factor=decay_factor
                )
            )
        else:
            tokens = ()
            enriched = original

        assessment = self.monitor.evaluate(decision, enriched)

        return Stage78RunResult(
            decision_id=decision.decision_id,
            cluster_id=decision.cluster_id,
            original_outcomes=original,
            enriched_outcomes=enriched,
            evaluation=assessment,
            injected_tokens=tokens,
            overlay_applied=bool(enable_trust_overlay and tokens),
            governance_unlocked=assessment.governance_unlocked,
            decay_factor=decay_factor,
        )

    def run_from_audit(
        self,
        decision: PromotionDecision,
        records: Sequence[Dict[str, Any]],
        trust_signals: Any,
        *,
        decision_id: Optional[str] = None,
        cluster_id: Optional[str] = None,
        enable_trust_overlay: bool = True,
        decay_factor: Optional[float] = None,
        include_unlabeled: bool = False,
    ) -> Stage78RunResult:
        """Full chain: COLLECT raw soft_gate audit rows, then run() the rest.

        Aggregation is per cluster: one audit log is shared by every candidate, so
        rows that carry no cluster id are dropped by default. Otherwise Stage 7
        would fill in this candidate's id and count other clusters' runs as its
        own. ``include_unlabeled=True`` restores the old (mixing) behaviour for
        legacy logs written before soft_gate recorded cluster_id.
        """
        if not include_unlabeled:
            records = filter_labeled_records(records)
        outcomes = self.collector.collect_from_soft_gate_audit(
            records,
            decision_id=decision_id or decision.decision_id,
            cluster_id=cluster_id or decision.cluster_id,
        )
        return self.run(
            decision,
            outcomes,
            trust_signals,
            enable_trust_overlay=enable_trust_overlay,
            decay_factor=decay_factor,
        )


# ============================================================================
# 3. SERIALIZATION / CLI
# ============================================================================


def _outcome_to_dict(o: PostPromotionOutcome) -> Dict[str, Any]:
    return {
        "outcome_id": o.outcome_id,
        "decision_id": o.decision_id,
        "cluster_id": o.cluster_id,
        "result": o.result,
        "signals": o.signals,
    }


def result_to_dict(result: Stage78RunResult) -> Dict[str, Any]:
    return {
        "version": "stage78_composable_runner_v01",
        "decision_id": result.decision_id,
        "cluster_id": result.cluster_id,
        "injected_tokens": list(result.injected_tokens),
        "overlay_applied": result.overlay_applied,
        "decay_factor": result.decay_factor,
        "governance_unlocked": result.governance_unlocked,
        "stability_status": result.evaluation.stability_status,
        "self_destruction_risk": result.evaluation.self_destruction_risk,
        "outcome_count": result.evaluation.outcome_count,
        "enriched_outcomes": [_outcome_to_dict(o) for o in result.enriched_outcomes],
        "evaluation": asdict(result.evaluation),
    }


class _SignalView:
    """Minimal DegradationSignals-like holder built from active attribute names."""

    _ATTRS = (
        "recovery_latency_increasing",
        "timeout_rate_increasing",
        "rollback_frequency_increasing",
        "pressure_increasing",
        "variance_increasing",
    )

    def __init__(self, active: Sequence[str]):
        active_set = set(active)
        for attr in self._ATTRS:
            setattr(self, attr, attr in active_set)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5.1 Stage 7+8: composable trust-overlay evaluation runner"
    )
    parser.add_argument(
        "--in", dest="in_path",
        default="reports/promotion_decision_v01.json",
        help="Stage 3 promotion decision report (input)",
    )
    parser.add_argument(
        "--audit-log",
        default="no_stall/soft_gate/audit/decision_output_audit.jsonl",
        help="soft_gate audit JSONL (Stage 7 COLLECT input)",
    )
    parser.add_argument(
        "--signals", default="",
        help="Comma-separated active phase7c degradation signals",
    )
    parser.add_argument("--decay-factor", type=float, default=None)
    parser.add_argument(
        "--no-overlay", action="store_true",
        help="Disable Stage 8 overlay (passthrough A/B baseline)",
    )
    parser.add_argument(
        "--include-unlabeled", action="store_true",
        help="Also count audit rows without cluster_id (legacy logs; mixes clusters)",
    )
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    report = json.loads(Path(args.in_path).read_text(encoding="utf-8"))
    decisions = _decisions_from_report(report)
    records = load_audit_log(args.audit_log)
    active = [s.strip() for s in args.signals.split(",") if s.strip()]
    trust_signals = _SignalView(active)

    runner = Stage78ComposableRunnerV01()
    results = [
        runner.run_from_audit(
            d, records, trust_signals,
            enable_trust_overlay=not args.no_overlay,
            decay_factor=args.decay_factor,
            include_unlabeled=args.include_unlabeled,
        )
        for d in decisions
    ]

    out = {
        "version": "stage78_composable_runner_v01",
        "source_report": args.in_path,
        "audit_log": args.audit_log,
        "active_signals": active,
        "any_governance_unlocked": any(r.governance_unlocked for r in results),
        "runs": [result_to_dict(r) for r in results],
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(out, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    for r in results:
        print(
            f"[{r.evaluation.stability_status:<12}] {r.cluster_id} "
            f"outcomes={r.evaluation.outcome_count:>3} "
            f"overlay={r.overlay_applied} "
            f"tokens={list(r.injected_tokens)} "
            f"unlocked={r.governance_unlocked}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
