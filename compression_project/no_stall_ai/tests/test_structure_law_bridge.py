from __future__ import annotations

from no_stall_ai.no_stall.structure_law_bridge import (
    constraints_to_conditions,
    graph_to_law_candidates,
    node_to_law_candidate,
)


def test_constraints_to_conditions_normalizes_threshold_and_flags() -> None:
    conditions = constraints_to_conditions(
        [
            "min_confidence>=0.7",
            "redundancy_decreasing=true",
            "latency_ms<300",
            "structural_delta_positive",
        ]
    )

    assert conditions["min_confidence"] == 0.7
    assert conditions["redundancy_decreasing"] is True
    assert conditions["structural_delta_positive"] is True
    assert "_expr" in conditions
    assert conditions["_expr"]["latency_ms"]["operator"] == "<"
    assert conditions["_expr"]["latency_ms"]["value"] == 300


def test_node_to_law_candidate_bridges_constraints() -> None:
    node = {
        "id": "node-A",
        "type": "Process",
        "intent": "sanitize payload",
        "constraints": ["min_confidence>=0.6", "structural_delta_positive"],
        "risk": 0.2,
        "cost": 1.0,
    }
    law = node_to_law_candidate(node)

    assert law["type"] == "structure_node"
    assert law["source_pattern"] == "node-A"
    assert law["conditions"]["min_confidence"] == 0.6
    assert law["conditions"]["structural_delta_positive"] is True
    assert 0.2 <= law["confidence"] <= 0.9


def test_graph_to_law_candidates_returns_errors_for_invalid_nodes() -> None:
    graph = {
        "nodes": [
            {"id": "valid-1", "type": "Input", "intent": "accept request"},
            {"id": "invalid-1", "type": "Process"},
            "bad-node",
        ],
        "edges": [],
    }
    laws, errors = graph_to_law_candidates(graph)

    assert len(laws) == 1
    assert len(errors) == 2

