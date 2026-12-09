"""
pattern_network_v01.py
Phase 5 - Stage 2: Pattern Network Builder.

Stage 1 (evidence_convergence_v01) answers "is THIS pattern converging?".
Stage 2 answers the next question:

    "Do the converged patterns form a reusable knowledge STRUCTURE?"

Responsibility separation (deliberate - keep stages decoupled):
    Stage 1: raw evidence        -> list[ConvergenceResult]
    Stage 2: ConvergenceResult   -> PatternNetwork          <-- this file
    Stage 3: PatternNetwork      -> PromotionDecision        (planned)
    Stage 4: PromotionDecision   -> soft_gate decision_output(planned)

This module therefore takes ConvergenceResult objects (NOT the raw db). The CLI
reads Stage 1's JSON report so the two stages chain without re-reading evidence.

v0.1 is fully DETERMINISTIC: relations are derived by rules over pattern roles
and keyword signatures - no LLM, so the network is reproducible and testable.

Run as a script:
    python no_stall/promotion/pattern_network_v01.py \
        --in reports/evidence_convergence_v01.json \
        --out reports/pattern_network_v01.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Allow running as a plain script (python no_stall/promotion/pattern_network_v01.py)
# in addition to `python -m no_stall.promotion.pattern_network_v01`.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.promotion.evidence_convergence_v01 import ConvergenceResult


# ============================================================================
# 1. ROLE CATALOG (deterministic pattern -> pipeline role)
# ============================================================================
#
# A pattern's *role* in the execution-stabilization pipeline is derived from
# which role keyword set its matched_keywords overlap most. Roles that sit on
# the pipeline (VALIDATION -> RECOVERY -> FAULT_TOLERANCE) get precedence edges;
# off-pipeline roles (ROBUSTNESS, DATA_INTEGRITY) only reinforce their own kind.

ROLE_KEYWORDS: Dict[str, frozenset] = {
    "VALIDATION": frozenset({
        "json", "schema", "parse", "parser", "parsing",
        "validate", "validator", "validation", "preflight", "mismatch",
    }),
    "RECOVERY": frozenset({
        "fallback", "recovery", "recover", "repair",
        "drift", "non-fatal", "warnings", "rollback",
    }),
    "FAULT_TOLERANCE": frozenset({
        "retry", "backoff", "exponential", "timeout",
        "network", "loop", "heartbeat",
    }),
    "ROBUSTNESS": frozenset({
        "utf-8", "utf8", "cp932", "encoding", "logging", "console", "path",
    }),
    "DATA_INTEGRITY": frozenset({
        "join", "outcome", "legacy", "task_id", "timestamp", "rows", "stabilize",
    }),
}

# Pipeline order: lower number "precedes" higher number in a stabilization flow.
PIPELINE_ORDER: Dict[str, int] = {
    "VALIDATION": 0,
    "RECOVERY": 1,
    "FAULT_TOLERANCE": 2,
}

UNKNOWN_ROLE = "UNCLASSIFIED"


def _derive_role(matched_keywords: Sequence[str]) -> str:
    """Pick the role whose signature best overlaps the matched keywords.

    Ties break by pipeline order first, then catalog order, for determinism.
    """
    kw = set(matched_keywords)
    best_role = UNKNOWN_ROLE
    best_overlap = 0
    for role, signature in ROLE_KEYWORDS.items():
        overlap = len(kw & signature)
        if overlap > best_overlap:
            best_overlap, best_role = overlap, role
        elif overlap == best_overlap and overlap > 0:
            # deterministic tie-break: prefer earlier pipeline stage, then name
            cur = PIPELINE_ORDER.get(best_role, 99)
            cand = PIPELINE_ORDER.get(role, 99)
            if (cand, role) < (cur, best_role):
                best_role = role
    return best_role


# ============================================================================
# 2. DATA MODEL
# ============================================================================


@dataclass(frozen=True)
class PatternNode:
    pattern_id: str
    strength: float
    support_count: int
    independence_count: int
    status: str                     # CONVERGED / WATCH / EXCLUDED
    theme: Optional[str] = None     # derived pipeline role


@dataclass(frozen=True)
class PatternEdge:
    source: str
    target: str
    relation: str                   # reinforces / specializes / precedes / conflicts
    weight: float
    reason: str


@dataclass(frozen=True)
class PatternCluster:
    cluster_id: str
    node_ids: List[str]
    dominant_theme: str
    cluster_strength: float
    promotion_class: str            # RULE_CANDIDATE / SINGLE_STRONG_RULE_CANDIDATE
                                    # / WATCH / INSUFFICIENT
    has_single_strong: bool = False


@dataclass(frozen=True)
class PatternNetwork:
    nodes: List[PatternNode]
    edges: List[PatternEdge]
    clusters: List[PatternCluster]
    summary: Dict[str, Any]


# ============================================================================
# 3. NODE CONSTRUCTION
# ============================================================================

# A node participates in the network only if it is CONVERGED or WATCH.
PARTICIPATING_STATUSES = ("CONVERGED", "WATCH")

WATCH_STRENGTH_FLOOR = 0.5          # strong-but-not-independent => WATCH, not gone

# Single very-strong pattern can stand as a rule on its own.
SINGLE_STRONG_MIN_STRENGTH = 0.90
SINGLE_STRONG_MIN_SUPPORT = 30
SINGLE_STRONG_MIN_INDEPENDENCE = 5

# Cluster-level promotion thresholds.
RULE_CANDIDATE_MIN_STRENGTH = 0.70
CORE_NODE_MIN_STRENGTH = 0.80
WATCH_MIN_STRENGTH = 0.50


def _status_for(result: ConvergenceResult) -> str:
    if result.converged:
        return "CONVERGED"
    if result.convergence_strength >= WATCH_STRENGTH_FLOOR:
        return "WATCH"
    return "EXCLUDED"


def _to_node(result: ConvergenceResult) -> PatternNode:
    return PatternNode(
        pattern_id=result.pattern_name,
        strength=result.convergence_strength,
        support_count=result.support,
        independence_count=result.independence,
        status=_status_for(result),
        theme=_derive_role(result.matched_keywords),
    )


def _is_single_strong(node: PatternNode) -> bool:
    return (
        node.strength >= SINGLE_STRONG_MIN_STRENGTH
        and node.support_count >= SINGLE_STRONG_MIN_SUPPORT
        and node.independence_count >= SINGLE_STRONG_MIN_INDEPENDENCE
    )


# ============================================================================
# 4. RELATION RULES (deterministic)
# ============================================================================
#
# For an unordered pair of participating nodes we emit at most one edge:
#   same role + strict keyword-subset -> specializes  (broader -> narrower)
#   same role                         -> reinforces
#   both on pipeline, different role  -> precedes      (earlier stage -> later)
#   otherwise                         -> no edge


def _relation_for(
    a: PatternNode,
    b: PatternNode,
    kw_a: frozenset,
    kw_b: frozenset,
) -> Optional[PatternEdge]:
    role_a, role_b = a.theme, b.theme

    if role_a == role_b and role_a != UNKNOWN_ROLE:
        if kw_a < kw_b:
            return PatternEdge(
                source=b.pattern_id, target=a.pattern_id, relation="specializes",
                weight=round(min(a.strength, b.strength), 4),
                reason=f"{b.pattern_id} generalizes {a.pattern_id} (same role {role_a})",
            )
        if kw_b < kw_a:
            return PatternEdge(
                source=a.pattern_id, target=b.pattern_id, relation="specializes",
                weight=round(min(a.strength, b.strength), 4),
                reason=f"{a.pattern_id} generalizes {b.pattern_id} (same role {role_a})",
            )
        return PatternEdge(
            source=a.pattern_id, target=b.pattern_id, relation="reinforces",
            weight=round(min(a.strength, b.strength), 4),
            reason=f"both carry role {role_a}",
        )

    order_a = PIPELINE_ORDER.get(role_a)
    order_b = PIPELINE_ORDER.get(role_b)
    if order_a is not None and order_b is not None and order_a != order_b:
        src, tgt = (a, b) if order_a < order_b else (b, a)
        return PatternEdge(
            source=src.pattern_id, target=tgt.pattern_id, relation="precedes",
            weight=round(min(a.strength, b.strength), 4),
            reason=f"{src.theme} precedes {tgt.theme} in stabilization pipeline",
        )

    return None


def _build_edges(
    nodes: Sequence[PatternNode],
    keyword_map: Dict[str, frozenset],
) -> List[PatternEdge]:
    edges: List[PatternEdge] = []
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            a, b = nodes[i], nodes[j]
            edge = _relation_for(
                a, b,
                keyword_map.get(a.pattern_id, frozenset()),
                keyword_map.get(b.pattern_id, frozenset()),
            )
            if edge is not None:
                edges.append(edge)
    return edges


# ============================================================================
# 5. CLUSTERING (connected components over edges)
# ============================================================================


def _connected_components(
    node_ids: Sequence[str],
    edges: Sequence[PatternEdge],
) -> List[List[str]]:
    parent = {nid: nid for nid in node_ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str) -> None:
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[ry] = rx

    for e in edges:
        if e.source in parent and e.target in parent:
            union(e.source, e.target)

    groups: Dict[str, List[str]] = {}
    for nid in node_ids:
        groups.setdefault(find(nid), []).append(nid)
    # Deterministic ordering: largest cluster first, then by lead node id.
    return sorted(groups.values(), key=lambda g: (-len(g), sorted(g)[0]))


def _cluster_strength(nodes: Sequence[PatternNode]) -> float:
    if not nodes:
        return 0.0
    strengths = [n.strength for n in nodes]
    max_s = max(strengths)
    mean_s = sum(strengths) / len(strengths)
    return round(0.7 * max_s + 0.3 * mean_s, 4)


def _classify_cluster(
    nodes: Sequence[PatternNode],
    cluster_strength: float,
) -> Tuple[str, bool]:
    node_count = len(nodes)
    has_single_strong = any(_is_single_strong(n) for n in nodes)
    has_core = any(n.strength >= CORE_NODE_MIN_STRENGTH for n in nodes)

    if (
        cluster_strength >= RULE_CANDIDATE_MIN_STRENGTH
        and node_count >= 2
        and has_core
    ):
        return "RULE_CANDIDATE", has_single_strong
    if node_count == 1 and has_single_strong:
        return "SINGLE_STRONG_RULE_CANDIDATE", True
    if has_single_strong:
        # strong solitary core that didn't meet the multi-node bar
        return "RULE_CANDIDATE", True
    if cluster_strength >= WATCH_MIN_STRENGTH and node_count >= 1:
        return "WATCH", has_single_strong
    return "INSUFFICIENT", has_single_strong


def _dominant_theme(nodes: Sequence[PatternNode]) -> str:
    # The strongest node defines the cluster's dominant role/theme.
    lead = max(nodes, key=lambda n: (n.strength, n.support_count))
    return lead.theme or UNKNOWN_ROLE


# ============================================================================
# 6. BUILDER
# ============================================================================


class PatternNetworkBuilder:
    """Builds a PatternNetwork from Stage 1 ConvergenceResult objects."""

    def build(self, results: Sequence[ConvergenceResult]) -> PatternNetwork:
        all_nodes = [_to_node(r) for r in results]
        keyword_map = {
            r.pattern_name: frozenset(r.matched_keywords) for r in results
        }

        participating = [n for n in all_nodes if n.status in PARTICIPATING_STATUSES]
        excluded = [n for n in all_nodes if n.status == "EXCLUDED"]

        edges = _build_edges(participating, keyword_map)

        node_ids = [n.pattern_id for n in participating]
        node_by_id = {n.pattern_id: n for n in participating}
        components = _connected_components(node_ids, edges)

        clusters: List[PatternCluster] = []
        for idx, group in enumerate(components):
            group_nodes = [node_by_id[nid] for nid in group]
            strength = _cluster_strength(group_nodes)
            promotion_class, has_single = _classify_cluster(group_nodes, strength)
            clusters.append(
                PatternCluster(
                    cluster_id=f"cluster_{idx:02d}",
                    node_ids=sorted(group),
                    dominant_theme=_dominant_theme(group_nodes),
                    cluster_strength=strength,
                    promotion_class=promotion_class,
                    has_single_strong=has_single,
                )
            )

        summary = self._summarize(all_nodes, participating, excluded, edges, clusters)
        return PatternNetwork(
            nodes=participating,
            edges=edges,
            clusters=clusters,
            summary=summary,
        )

    @staticmethod
    def _summarize(
        all_nodes: Sequence[PatternNode],
        participating: Sequence[PatternNode],
        excluded: Sequence[PatternNode],
        edges: Sequence[PatternEdge],
        clusters: Sequence[PatternCluster],
    ) -> Dict[str, Any]:
        promo_dist: Dict[str, int] = {}
        for c in clusters:
            promo_dist[c.promotion_class] = promo_dist.get(c.promotion_class, 0) + 1
        rule_candidate_clusters = [
            c.cluster_id for c in clusters
            if c.promotion_class in ("RULE_CANDIDATE", "SINGLE_STRONG_RULE_CANDIDATE")
        ]
        return {
            "total_patterns": len(all_nodes),
            "participating_nodes": len(participating),
            "excluded_patterns": sorted(n.pattern_id for n in excluded),
            "num_edges": len(edges),
            "num_clusters": len(clusters),
            "promotion_class_distribution": promo_dist,
            "rule_candidate_clusters": rule_candidate_clusters,
        }


# ============================================================================
# 7. SERIALIZATION / CLI
# ============================================================================


def network_to_dict(network: PatternNetwork) -> Dict[str, Any]:
    return {
        "version": "pattern_network_v01",
        "nodes": [asdict(n) for n in network.nodes],
        "edges": [asdict(e) for e in network.edges],
        "clusters": [asdict(c) for c in network.clusters],
        "summary": network.summary,
    }


def _results_from_stage1_report(report: Dict[str, Any]) -> List[ConvergenceResult]:
    """Reconstruct ConvergenceResult objects from a Stage 1 JSON report."""
    fields = {
        "pattern_name", "support", "independence", "consistency",
        "coverage", "convergence_strength", "matched_keywords", "sample_texts",
    }
    results: List[ConvergenceResult] = []
    for item in report.get("results", []):
        kwargs = {k: item[k] for k in fields if k in item}
        results.append(ConvergenceResult(**kwargs))
    return results


def build_network_report(stage1_report_path: str | Path) -> Dict[str, Any]:
    report = json.loads(Path(stage1_report_path).read_text(encoding="utf-8"))
    results = _results_from_stage1_report(report)
    network = PatternNetworkBuilder().build(results)
    out = network_to_dict(network)
    out["source_report"] = str(stage1_report_path)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5 Stage 2: Pattern Network Builder"
    )
    parser.add_argument(
        "--in",
        dest="in_path",
        default="reports/evidence_convergence_v01.json",
        help="Stage 1 convergence report (input)",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Optional path to write the pattern network JSON report",
    )
    args = parser.parse_args(argv)

    report = build_network_report(args.in_path)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    s = report["summary"]
    print(
        f"Nodes: {s['participating_nodes']} participating "
        f"({s['total_patterns']} total, excluded={s['excluded_patterns'] or 'none'})"
    )
    print(f"Edges: {s['num_edges']}, Clusters: {s['num_clusters']}")
    print("-" * 60)
    for c in report["clusters"]:
        print(
            f"[{c['promotion_class']:<28}] {c['cluster_id']} "
            f"theme={c['dominant_theme']:<15} "
            f"strength={c['cluster_strength']:.3f} "
            f"nodes={c['node_ids']}"
        )
    if report["edges"]:
        print("-" * 60)
        for e in report["edges"]:
            print(f"  {e['source']} --{e['relation']}--> {e['target']} (w={e['weight']:.3f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
