"""
Tests for Phase 5 Stage 2: Pattern Network Builder.

Deterministic coverage (no LLM in v0.1):
  1. Only CONVERGED/WATCH patterns become nodes; EXCLUDED are dropped
  2. EXCLUDED patterns are reported in summary, not in nodes
  3. VALIDATION precedes RECOVERY (JSON -> Config edge)
  4. VALIDATION precedes FAULT_TOLERANCE (JSON -> Retry edge)
  5. independence<2 (excluded) does not enter a cluster / raise its strength
  6. cluster_strength is computed and in [0, 1]
  7. strong multi-node cluster -> RULE_CANDIDATE
  8. lone very-strong pattern -> SINGLE_STRONG_RULE_CANDIDATE
  9. empty input does not crash
 10. same-role patterns -> reinforces edge
 11. report JSON has a stable schema
"""

import json
from pathlib import Path

import pytest

from no_stall.promotion.evidence_convergence_v01 import ConvergenceResult
from no_stall.promotion.pattern_network_v01 import (
    PatternNetworkBuilder,
    PatternNode,
    build_network_report,
    network_to_dict,
)


def _result(
    name: str,
    *,
    strength: float,
    support: int,
    independence: int,
    keywords: list[str],
    consistency: float = 1.0,
    coverage: float = 1.0,
) -> ConvergenceResult:
    return ConvergenceResult(
        pattern_name=name,
        support=support,
        independence=independence,
        consistency=consistency,
        coverage=coverage,
        convergence_strength=strength,
        matched_keywords=sorted(keywords),
        sample_texts=[],
    )


# Canonical fixtures mirroring the real experience_db convergence output.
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
OUTCOME = _result(           # independence=1 -> excluded
    "Outcome_Join_Stability",
    strength=0.279, support=13, independence=1,
    keywords=["join", "outcome", "legacy", "task_id", "timestamp"],
)
ENCODING = _result(          # independence=1 -> excluded
    "Encoding_Robustness",
    strength=0.227, support=10, independence=1,
    keywords=["utf-8", "encoding", "logging"],
)

ALL_FIVE = [JSON, CONFIG, RETRY, OUTCOME, ENCODING]


def _edge(network, src, tgt):
    return next(
        (e for e in network.edges if e.source == src and e.target == tgt),
        None,
    )


def test_only_converged_or_watch_become_nodes():
    net = PatternNetworkBuilder().build(ALL_FIVE)
    statuses = {n.status for n in net.nodes}
    assert statuses <= {"CONVERGED", "WATCH"}
    assert "EXCLUDED" not in statuses
    node_ids = {n.pattern_id for n in net.nodes}
    assert node_ids == {
        "JSON_Schema_Error_Handling",
        "Config_Recovery_Robustness",
        "Retry_Backoff_Strategy",
    }


def test_excluded_reported_in_summary_not_in_nodes():
    net = PatternNetworkBuilder().build(ALL_FIVE)
    node_ids = {n.pattern_id for n in net.nodes}
    assert "Outcome_Join_Stability" not in node_ids
    assert "Encoding_Robustness" not in node_ids
    assert net.summary["excluded_patterns"] == [
        "Encoding_Robustness",
        "Outcome_Join_Stability",
    ]


def test_validation_precedes_recovery():
    net = PatternNetworkBuilder().build([JSON, CONFIG])
    edge = _edge(net, "JSON_Schema_Error_Handling", "Config_Recovery_Robustness")
    assert edge is not None
    assert edge.relation == "precedes"


def test_validation_precedes_fault_tolerance():
    net = PatternNetworkBuilder().build([JSON, RETRY])
    edge = _edge(net, "JSON_Schema_Error_Handling", "Retry_Backoff_Strategy")
    assert edge is not None
    assert edge.relation == "precedes"
    # the target is the fault-tolerance role node
    retry_node = next(n for n in net.nodes if n.pattern_id == "Retry_Backoff_Strategy")
    assert retry_node.theme == "FAULT_TOLERANCE"


def test_excluded_pattern_not_in_any_cluster():
    net = PatternNetworkBuilder().build(ALL_FIVE)
    clustered = {nid for c in net.clusters for nid in c.node_ids}
    assert "Outcome_Join_Stability" not in clustered
    assert "Encoding_Robustness" not in clustered


def test_cluster_strength_in_range():
    net = PatternNetworkBuilder().build(ALL_FIVE)
    assert len(net.clusters) == 1
    cs = net.clusters[0].cluster_strength
    assert 0.0 <= cs <= 1.0
    assert cs == pytest.approx(0.877, abs=0.01)


def test_strong_multinode_cluster_is_rule_candidate():
    net = PatternNetworkBuilder().build([JSON, CONFIG, RETRY])
    assert len(net.clusters) == 1
    cluster = net.clusters[0]
    assert cluster.promotion_class == "RULE_CANDIDATE"
    assert cluster.dominant_theme == "VALIDATION"
    assert cluster.has_single_strong is True


def test_lone_very_strong_pattern_is_single_strong_candidate():
    net = PatternNetworkBuilder().build([JSON])
    assert len(net.clusters) == 1
    cluster = net.clusters[0]
    assert cluster.promotion_class == "SINGLE_STRONG_RULE_CANDIDATE"
    assert cluster.node_ids == ["JSON_Schema_Error_Handling"]


def test_empty_input_does_not_crash():
    net = PatternNetworkBuilder().build([])
    assert net.nodes == []
    assert net.edges == []
    assert net.clusters == []
    assert net.summary["total_patterns"] == 0
    assert net.summary["num_clusters"] == 0


def test_same_role_patterns_reinforce():
    # Two distinct VALIDATION-role patterns with no subset relation.
    schema_a = _result(
        "Schema_Preflight",
        strength=0.80, support=40, independence=5,
        keywords=["json", "schema", "validate"],
    )
    schema_b = _result(
        "Parser_Strictness",
        strength=0.75, support=30, independence=4,
        keywords=["parse", "parser", "mismatch"],
    )
    net = PatternNetworkBuilder().build([schema_a, schema_b])
    assert len(net.edges) == 1
    assert net.edges[0].relation == "reinforces"
    assert len(net.clusters) == 1


def test_build_network_report_schema(tmp_path: Path):
    # Write a minimal Stage 1 report and chain Stage 2 off it.
    stage1 = {
        "version": "evidence_convergence_v01",
        "results": [
            {
                "pattern_name": "JSON_Schema_Error_Handling",
                "support": 150, "independence": 10, "consistency": 1.0,
                "coverage": 1.0, "convergence_strength": 0.928,
                "matched_keywords": ["json", "schema", "validate", "fallback"],
                "sample_texts": [],
            },
            {
                "pattern_name": "Retry_Backoff_Strategy",
                "support": 42, "independence": 2, "consistency": 1.0,
                "coverage": 1.0, "convergence_strength": 0.643,
                "matched_keywords": ["retry", "backoff", "network", "timeout"],
                "sample_texts": [],
            },
        ],
    }
    report_path = tmp_path / "stage1.json"
    report_path.write_text(json.dumps(stage1), encoding="utf-8")

    report = build_network_report(report_path)
    assert report["version"] == "pattern_network_v01"
    for key in ("nodes", "edges", "clusters", "summary", "source_report"):
        assert key in report
    assert report["summary"]["participating_nodes"] == 2
    # JSON precedes Retry across the pipeline.
    relations = {(e["source"], e["target"], e["relation"]) for e in report["edges"]}
    assert (
        "JSON_Schema_Error_Handling",
        "Retry_Backoff_Strategy",
        "precedes",
    ) in relations
