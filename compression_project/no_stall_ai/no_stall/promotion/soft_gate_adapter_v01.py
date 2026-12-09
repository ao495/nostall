"""
soft_gate_adapter_v01.py
Phase 5 - Stage 4: Soft-Gate Adapter.

The end of the Knowledge Promotion pipeline. Stage 3 produced a
PromotionDecision (HARD / SOFT / OBSERVE / REJECT). Stage 4 translates that into
the decision_output schema that the EXISTING soft_gate_v01.py already consumes,
so promotion candidates flow into NoStall's audited, WARN-only soft gate.

Responsibility boundary (kept strict):
    Stage 3 DECIDES   (promotion_type, scores)
    Stage 4 TRANSLATES (this file - no judgment, just schema conversion)
    soft_gate_v01 EXECUTES (WARN-only, audit, never blocks)

This module deliberately makes NO new promotion judgments. It is a pure,
fail-safe translation layer:

    HARD    -> GO        (coded but does NOT fire on current real data)
    SOFT    -> WATCH     (the real cluster_00 path)
    OBSERVE -> HOLD
    REJECT  -> HOLD
    unknown -> HOLD      (fail-safe)

The output is shaped to satisfy soft_gate_v01.InputValidator (9 required fields,
GO has empty reasons + null reassessment, WATCH/HOLD have non-empty reasons +
non-null reassessment) AND DecisionTransformer (reasons are dicts with
"interpretation"/"metric", next_actions are dicts with "description").

Run as a script:
    python no_stall/promotion/soft_gate_adapter_v01.py \
        --in reports/promotion_decision_v01.json \
        --out reports/soft_gate_adapter_v01.json
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.promotion.promotion_decision_v01 import (
    PromotionDecision,
    GOVERNANCE_UNVALIDATED_CEILING,
    HARD_MIN_GOVERNANCE,
    HARD_MAX_RISK,
    HARD_MIN_IMPACT,
    SOFT_MAX_RISK,
)


# ============================================================================
# 1. MAPPING TABLE (fail-safe)
# ============================================================================

PROMOTION_TO_DECISION: Dict[str, str] = {
    "HARD": "GO",
    "SOFT": "WATCH",
    "OBSERVE": "HOLD",
    "REJECT": "HOLD",
}
FAIL_SAFE_DECISION = "HOLD"

ACTIVE_PROFILE = "knowledge_promotion_layer_v01"
REASSESSMENT_WINDOW_DAYS = 7


def map_decision(promotion_type: str) -> str:
    """Map a promotion_type to a soft_gate decision, defaulting to HOLD."""
    return PROMOTION_TO_DECISION.get(promotion_type, FAIL_SAFE_DECISION)


# ============================================================================
# 2. GATE RESULTS (4 subkeys: PASS / WATCH / HOLD)
# ============================================================================


def _gate_results(decision: PromotionDecision) -> Dict[str, str]:
    # evidence_freshness: do we have enough recent/frequent evidence?
    evidence_freshness = "PASS" if decision.frequency >= 0.5 else "WATCH"

    # trust_confidence: confident AND governance-validated?
    if decision.confidence >= 0.70 and decision.governance >= HARD_MIN_GOVERNANCE:
        trust_confidence = "PASS"
    elif decision.confidence >= 0.50:
        trust_confidence = "WATCH"
    else:
        trust_confidence = "HOLD"

    # pressure_profile: how risky is enforcing this?
    if decision.risk <= HARD_MAX_RISK:
        pressure_profile = "PASS"
    elif decision.risk <= SOFT_MAX_RISK:
        pressure_profile = "WATCH"
    else:
        pressure_profile = "HOLD"

    # non_interference: safe to enforce without disturbing behavior?
    non_interference = "PASS" if decision.governance >= HARD_MIN_GOVERNANCE else "WATCH"

    return {
        "evidence_freshness": evidence_freshness,
        "trust_confidence": trust_confidence,
        "pressure_profile": pressure_profile,
        "non_interference": non_interference,
    }


# ============================================================================
# 3. REASONS / NEXT ACTIONS
# ============================================================================


def _has_latency_action(decision: PromotionDecision) -> bool:
    return any("latency" in a.lower() for a in decision.required_actions)


def _build_reasons(decision: PromotionDecision, target: str) -> List[Dict[str, str]]:
    """Reasons must be EMPTY for GO and NON-EMPTY for WATCH/HOLD."""
    if target == "GO":
        return []

    reasons: List[Dict[str, str]] = []

    if target == "WATCH":
        reasons.append({
            "metric": "promotion_type",
            "interpretation": (
                f"Promotion type is {decision.promotion_type}; "
                "route through warn-only soft gate"
            ),
        })
    else:  # HOLD
        reasons.append({
            "metric": "promotion_type",
            "interpretation": (
                f"Held: promotion_type={decision.promotion_type} not eligible "
                "for active soft-gate routing"
            ),
        })

    if decision.governance >= GOVERNANCE_UNVALIDATED_CEILING:
        reasons.append({
            "metric": "governance",
            "interpretation": (
                f"Governance capped at {GOVERNANCE_UNVALIDATED_CEILING:.2f} "
                "until post-promotion outcome observation"
            ),
        })

    if decision.risk > SOFT_MAX_RISK:
        reasons.append({
            "metric": "risk",
            "interpretation": f"Elevated risk {decision.risk:.2f} from weak/unstable nodes",
        })

    if _has_latency_action(decision):
        reasons.append({
            "metric": "side_effects",
            "interpretation": (
                "Fault-tolerance role detected; "
                "monitor retry/backoff latency side effects"
            ),
        })

    return reasons


def _next_actions(decision: PromotionDecision) -> List[Dict[str, str]]:
    # required_actions is always non-empty (Stage 3 guarantees >=3 entries).
    return [{"description": a} for a in decision.required_actions]


# ============================================================================
# 4. REASSESSMENT
# ============================================================================


def _reassessment(
    target: str, now: datetime
) -> tuple[Optional[str], Optional[str]]:
    """GO -> (None, None); WATCH/HOLD -> (date, criteria)."""
    if target == "GO":
        return None, None
    date = (now + timedelta(days=REASSESSMENT_WINDOW_DAYS)).isoformat()
    criteria = (
        f"Promote to HARD only when governance>={HARD_MIN_GOVERNANCE:.2f}, "
        f"risk<={HARD_MAX_RISK:.2f}, impact>={HARD_MIN_IMPACT:.2f}, and a "
        "regression-free observation window has elapsed."
    )
    return date, criteria


# ============================================================================
# 5. SINGLE-DECISION CONVERSION
# ============================================================================


def promotion_decision_to_decision_output(
    decision: PromotionDecision,
    *,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Convert one PromotionDecision into a soft_gate decision_output dict."""
    now = now or datetime.now(timezone.utc)
    target = map_decision(decision.promotion_type)

    reasons = _build_reasons(decision, target)
    next_actions = _next_actions(decision)
    reassessment_date, reassessment_criteria = _reassessment(target, now)

    rationale_text = " | ".join(decision.rationale) if decision.rationale else (
        f"{decision.promotion_type} promotion for {decision.cluster_id}"
    )

    return {
        "decision": target,
        "timestamp": now.isoformat(),
        "active_profile": ACTIVE_PROFILE,
        "gate_results": _gate_results(decision),
        "reasons": reasons,
        "next_actions": next_actions,
        "monitoring": {
            "source_cluster": decision.cluster_id,
            "source_theme": decision.source_theme,
            "promotion_type": decision.promotion_type,
            "final_score": decision.final_score,
            "watch_metrics": _watch_metrics(decision),
        },
        "reassessment_date": reassessment_date,
        "reassessment_criteria": reassessment_criteria,
        "decision_rationale": rationale_text,
    }


def _watch_metrics(decision: PromotionDecision) -> List[str]:
    metrics = ["governance", "risk", "confidence"]
    if _has_latency_action(decision):
        metrics.append("retry_backoff_latency")
    return metrics


# ============================================================================
# 6. ADAPTER
# ============================================================================


class SoftGateAdapterV01:
    """Translates Stage 3 PromotionDecisions into soft_gate decision_outputs."""

    def convert(
        self,
        decisions: Sequence[PromotionDecision],
        *,
        now: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        return [
            promotion_decision_to_decision_output(d, now=now) for d in decisions
        ]


# ============================================================================
# 7. SERIALIZATION / CLI
# ============================================================================


def _decisions_from_report(report: Dict[str, Any]) -> List[PromotionDecision]:
    return [PromotionDecision(**item) for item in report.get("decisions", [])]


def build_adapter_report(
    stage3_report_path: str | Path,
    *,
    verify: bool = True,
) -> Dict[str, Any]:
    report = json.loads(Path(stage3_report_path).read_text(encoding="utf-8"))
    decisions = _decisions_from_report(report)
    outputs = SoftGateAdapterV01().convert(decisions)

    validated: Optional[bool] = None
    if verify:
        validated = _verify_outputs(outputs)

    dist: Dict[str, int] = {}
    for o in outputs:
        dist[o["decision"]] = dist.get(o["decision"], 0) + 1

    return {
        "version": "soft_gate_adapter_v01",
        "source_report": str(stage3_report_path),
        "num_outputs": len(outputs),
        "decision_distribution": dist,
        "soft_gate_validated": validated,
        "decision_outputs": outputs,
    }


def _verify_outputs(outputs: Sequence[Dict[str, Any]]) -> bool:
    """Confirm every output passes the existing soft_gate input contract."""
    try:
        from no_stall.soft_gate.soft_gate_v01 import InputValidator, InputContractError
    except Exception:
        return False
    for o in outputs:
        try:
            InputValidator.validate(o)
        except InputContractError:
            return False
    return True


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5 Stage 4: Soft-Gate Adapter"
    )
    parser.add_argument(
        "--in",
        dest="in_path",
        default="reports/promotion_decision_v01.json",
        help="Stage 3 promotion decision report (input)",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Optional path to write the soft_gate adapter JSON report",
    )
    args = parser.parse_args(argv)

    report = build_adapter_report(args.in_path)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"Outputs: {report['num_outputs']} "
        f"({report['decision_distribution']}) "
        f"soft_gate_validated={report['soft_gate_validated']}"
    )
    print("-" * 60)
    for o in report["decision_outputs"]:
        gr = o["gate_results"]
        print(
            f"[{o['decision']:<6}] {o['monitoring']['source_cluster']} "
            f"({o['monitoring']['promotion_type']}) "
            f"gates: ef={gr['evidence_freshness']} tc={gr['trust_confidence']} "
            f"pp={gr['pressure_profile']} ni={gr['non_interference']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
