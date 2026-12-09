"""
promotion_decision_v01.py
Phase 5 - Stage 3: Rule Promotion Decision Logic.

Stage 2 produced a PatternNetwork whose clusters carry a *candidate* label
(RULE_CANDIDATE / SINGLE_STRONG_RULE_CANDIDATE / WATCH / INSUFFICIENT). Stage 3
makes the operational call:

    "May this knowledge structure be promoted to a NoStall operating rule,
     and if so as HARD (enforce), SOFT (warn/recommend), or OBSERVE (watch)?"

Responsibility separation:
    Stage 1: raw evidence      -> ConvergenceResult
    Stage 2: ConvergenceResult -> PatternNetwork
    Stage 3: PatternNetwork    -> list[PromotionDecision]   <-- this file
    Stage 4: PromotionDecision -> soft_gate decision_output (planned)

Two structural safeguards make first-pass promotion conservative *by design*:

  1. Governance is capped at GOVERNANCE_UNVALIDATED_CEILING until a real
     post-promotion regression window has been observed (that observation is
     Stage 4's job). HARD requires governance >= 0.80, so nothing can be HARD
     on its first evaluation - strong candidates land on SOFT and earn HARD.

  2. Impact is driven by network structure (pipeline coverage + edge quality),
     so a lone strong pattern cannot reach the impact floor for HARD. Only a
     genuine validation -> recovery -> fault_tolerance structure can.

v0.1 scoring is deterministic (no LLM), so decisions are reproducible/testable.

Run as a script:
    python no_stall/promotion/promotion_decision_v01.py \
        --in reports/pattern_network_v01.json \
        --out reports/promotion_decision_v01.json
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

from no_stall.promotion.pattern_network_v01 import (
    PatternNode,
    PatternEdge,
    PatternCluster,
    PatternNetwork,
    PIPELINE_ORDER,
)


# ============================================================================
# 1. DATA MODEL
# ============================================================================


@dataclass(frozen=True)
class PromotionDecision:
    decision_id: str
    cluster_id: str
    source_theme: str
    promotion_type: str             # HARD / SOFT / OBSERVE / REJECT
    confidence: float
    frequency: float
    impact: float
    governance: float
    risk: float
    final_score: float
    rationale: List[str] = field(default_factory=list)
    required_actions: List[str] = field(default_factory=list)


# ============================================================================
# 2. SCORING CONSTANTS
# ============================================================================

# final_score weights (sum of positive weights = 0.90, risk subtracts).
W_CONFIDENCE = 0.35
W_FREQUENCY = 0.20
W_IMPACT = 0.20
W_GOVERNANCE = 0.15
W_RISK = 0.10

# Support needed for frequency to saturate at 1.0.
FREQUENCY_SATURATION = 100.0

# Impact is mostly structural: how much of the stabilization pipeline is
# covered, plus how strong the intra-cluster edges are.
W_PIPELINE_COVERAGE = 0.6
W_EDGE_QUALITY = 0.4
PIPELINE_ROLE_COUNT = len(PIPELINE_ORDER)   # VALIDATION/RECOVERY/FAULT_TOLERANCE

# Governance cannot exceed this until Stage 4 observes a regression-free window.
GOVERNANCE_UNVALIDATED_CEILING = 0.70

# Risk: nodes below these are "weak" and add risk.
WEAK_NODE_STRENGTH = 0.55
WEAK_NODE_INDEPENDENCE = 2
RISK_BASE = 0.10                    # baseline operational risk of any change

# Promotion thresholds.
HARD_MIN_FINAL = 0.85
HARD_MIN_GOVERNANCE = 0.80
HARD_MAX_RISK = 0.20
HARD_MIN_IMPACT = 0.70

SOFT_MIN_FINAL = 0.65
SOFT_MIN_CONFIDENCE = 0.70
SOFT_MAX_RISK = 0.40

OBSERVE_MIN_FINAL = 0.45
OBSERVE_MIN_CONFIDENCE = 0.50


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


# ============================================================================
# 3. SCORE COMPONENTS
# ============================================================================


def _frequency(nodes: Sequence[PatternNode]) -> float:
    total_support = sum(n.support_count for n in nodes)
    return _clamp(total_support / FREQUENCY_SATURATION)


def _pipeline_coverage(nodes: Sequence[PatternNode]) -> float:
    roles = {n.theme for n in nodes if n.theme in PIPELINE_ORDER}
    return len(roles) / PIPELINE_ROLE_COUNT


def _edge_quality(node_ids: Sequence[str], edges: Sequence[PatternEdge]) -> float:
    ids = set(node_ids)
    intra = [e for e in edges if e.source in ids and e.target in ids]
    if not intra:
        return 0.0
    return sum(e.weight for e in intra) / len(intra)


def _impact(
    nodes: Sequence[PatternNode],
    node_ids: Sequence[str],
    edges: Sequence[PatternEdge],
) -> float:
    coverage = _pipeline_coverage(nodes)
    edge_quality = _edge_quality(node_ids, edges)
    return _clamp(W_PIPELINE_COVERAGE * coverage + W_EDGE_QUALITY * edge_quality)


def _independence_factor(nodes: Sequence[PatternNode]) -> float:
    if not nodes:
        return 0.0
    return sum(1.0 - 1.0 / max(n.independence_count, 1) for n in nodes) / len(nodes)


def _governance(nodes: Sequence[PatternNode], frequency: float) -> float:
    raw = 0.5 * _independence_factor(nodes) + 0.5 * frequency
    return _clamp(min(GOVERNANCE_UNVALIDATED_CEILING, raw))


def _weak_nodes(nodes: Sequence[PatternNode]) -> List[PatternNode]:
    return [
        n for n in nodes
        if n.strength < WEAK_NODE_STRENGTH
        or n.independence_count < WEAK_NODE_INDEPENDENCE
    ]


def _risk(nodes: Sequence[PatternNode]) -> float:
    if not nodes:
        return 1.0
    weak_fraction = len(_weak_nodes(nodes)) / len(nodes)
    return _clamp(RISK_BASE + 0.5 * weak_fraction)


# ============================================================================
# 4. CLASSIFICATION (pure, unit-testable)
# ============================================================================


def classify_promotion_type(
    *,
    confidence: float,
    impact: float,
    governance: float,
    risk: float,
    final_score: float,
) -> str:
    if (
        final_score >= HARD_MIN_FINAL
        and governance >= HARD_MIN_GOVERNANCE
        and risk <= HARD_MAX_RISK
        and impact >= HARD_MIN_IMPACT
    ):
        return "HARD"
    if (
        final_score >= SOFT_MIN_FINAL
        and confidence >= SOFT_MIN_CONFIDENCE
        and risk <= SOFT_MAX_RISK
    ):
        return "SOFT"
    if final_score >= OBSERVE_MIN_FINAL and confidence >= OBSERVE_MIN_CONFIDENCE:
        return "OBSERVE"
    return "REJECT"


# ============================================================================
# 5. RATIONALE & REQUIRED ACTIONS
# ============================================================================


def _rationale(
    cluster: PatternCluster,
    *,
    confidence: float,
    frequency: float,
    impact: float,
    governance: float,
    risk: float,
    final_score: float,
    promotion_type: str,
) -> List[str]:
    lines = [
        f"cluster {cluster.cluster_id} ({cluster.promotion_class}, "
        f"theme={cluster.dominant_theme}) -> {promotion_type}",
        f"confidence={confidence:.3f} (cluster_strength)",
        f"frequency={frequency:.3f}, impact={impact:.3f} (pipeline+edges)",
        f"governance={governance:.3f}, risk={risk:.3f}, final={final_score:.3f}",
    ]
    if governance >= GOVERNANCE_UNVALIDATED_CEILING:
        lines.append(
            "governance capped at "
            f"{GOVERNANCE_UNVALIDATED_CEILING:.2f}: no post-promotion regression "
            "window observed yet (Stage 4 must collect outcomes before HARD)."
        )
    if promotion_type == "SOFT":
        lines.append("strong candidate routed SOFT first to avoid behavior shock.")
    return lines


def _required_actions(
    promotion_type: str,
    nodes: Sequence[PatternNode],
) -> List[str]:
    roles = {n.theme for n in nodes}

    if promotion_type == "HARD":
        return [
            "Enforce as deterministic gate via soft_gate (WARN-BLOCK mode)",
            "Preserve rollback path and kill-switch",
            "Maintain continuous regression monitoring",
        ]
    if promotion_type == "SOFT":
        actions = [
            "Route through soft_gate_v01 before hard enforcement",
            "Collect post-promotion outcome records",
            "Require regression-free observation window before HARD promotion",
        ]
        if "FAULT_TOLERANCE" in roles:
            actions.append("Monitor retry/backoff latency side effects")
        return actions
    if promotion_type == "OBSERVE":
        return [
            "Log pattern occurrences (no enforcement)",
            "Accumulate more independent evidence (raise independence/support)",
            "Re-evaluate once convergence strengthens",
        ]
    return [
        "No promotion",
        "Insufficient confidence or structure for an operating rule",
        "Continue Stage 1 evidence collection",
    ]


# ============================================================================
# 6. ENGINE
# ============================================================================


class PromotionDecisionEngine:
    """Turns a PatternNetwork into per-cluster PromotionDecision objects."""

    def evaluate(self, network: PatternNetwork) -> List[PromotionDecision]:
        node_by_id = {n.pattern_id: n for n in network.nodes}
        decisions: List[PromotionDecision] = []

        for cluster in network.clusters:
            nodes = [node_by_id[nid] for nid in cluster.node_ids if nid in node_by_id]
            if not nodes:
                continue

            confidence = _clamp(cluster.cluster_strength)
            frequency = _frequency(nodes)
            impact = _impact(nodes, cluster.node_ids, network.edges)
            governance = _governance(nodes, frequency)
            risk = _risk(nodes)

            final_score = _clamp(
                W_CONFIDENCE * confidence
                + W_FREQUENCY * frequency
                + W_IMPACT * impact
                + W_GOVERNANCE * governance
                - W_RISK * risk
            )

            promotion_type = classify_promotion_type(
                confidence=confidence,
                impact=impact,
                governance=governance,
                risk=risk,
                final_score=final_score,
            )

            decisions.append(
                PromotionDecision(
                    decision_id=f"promotion_{cluster.cluster_id}",
                    cluster_id=cluster.cluster_id,
                    source_theme=cluster.dominant_theme,
                    promotion_type=promotion_type,
                    confidence=round(confidence, 4),
                    frequency=round(frequency, 4),
                    impact=round(impact, 4),
                    governance=round(governance, 4),
                    risk=round(risk, 4),
                    final_score=round(final_score, 4),
                    rationale=_rationale(
                        cluster,
                        confidence=confidence,
                        frequency=frequency,
                        impact=impact,
                        governance=governance,
                        risk=risk,
                        final_score=final_score,
                        promotion_type=promotion_type,
                    ),
                    required_actions=_required_actions(promotion_type, nodes),
                )
            )

        return decisions


# ============================================================================
# 7. SERIALIZATION / CLI
# ============================================================================


def decisions_to_dict(decisions: Sequence[PromotionDecision]) -> Dict[str, Any]:
    dist: Dict[str, int] = {}
    for d in decisions:
        dist[d.promotion_type] = dist.get(d.promotion_type, 0) + 1
    return {
        "version": "promotion_decision_v01",
        "num_decisions": len(decisions),
        "promotion_type_distribution": dist,
        "decisions": [asdict(d) for d in decisions],
    }


def _network_from_report(report: Dict[str, Any]) -> PatternNetwork:
    nodes = [PatternNode(**n) for n in report.get("nodes", [])]
    edges = [PatternEdge(**e) for e in report.get("edges", [])]
    clusters = [PatternCluster(**c) for c in report.get("clusters", [])]
    return PatternNetwork(
        nodes=nodes,
        edges=edges,
        clusters=clusters,
        summary=report.get("summary", {}),
    )


def build_promotion_report(stage2_report_path: str | Path) -> Dict[str, Any]:
    report = json.loads(Path(stage2_report_path).read_text(encoding="utf-8"))
    network = _network_from_report(report)
    decisions = PromotionDecisionEngine().evaluate(network)
    out = decisions_to_dict(decisions)
    out["source_report"] = str(stage2_report_path)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5 Stage 3: Rule Promotion Decision Logic"
    )
    parser.add_argument(
        "--in",
        dest="in_path",
        default="reports/pattern_network_v01.json",
        help="Stage 2 pattern network report (input)",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Optional path to write the promotion decision JSON report",
    )
    args = parser.parse_args(argv)

    report = build_promotion_report(args.in_path)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    print(
        f"Decisions: {report['num_decisions']} "
        f"({report['promotion_type_distribution']})"
    )
    print("-" * 60)
    for d in report["decisions"]:
        print(
            f"[{d['promotion_type']:<8}] {d['cluster_id']} "
            f"theme={d['source_theme']:<15} "
            f"final={d['final_score']:.3f} "
            f"(conf={d['confidence']:.2f} freq={d['frequency']:.2f} "
            f"impact={d['impact']:.2f} gov={d['governance']:.2f} risk={d['risk']:.2f})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
