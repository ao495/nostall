from __future__ import annotations

import math

from no_stall_ai.no_stall.structure_astar import (
    astar_search,
    estimate_drift_sigma,
    evaluate_law_conditions,
)
from no_stall_ai.no_stall.structure_law_bridge import node_to_law_candidate


def _sample_graph() -> dict:
    return {
        "nodes": [
            {
                "id": "start",
                "type": "Input",
                "intent": "accept payload",
                "io_schema": {"outputs": {"payload": "json"}},
                "cost": 1.0,
                "risk": 0.1,
            },
            {
                "id": "safe",
                "type": "Process",
                "intent": "validate payload",
                "io_schema": {"inputs": {"payload": "json"}, "outputs": {"payload": "json"}},
                "constraints": ["sigma>=0.5", "structural_delta_positive"],
                "cost": 1.0,
                "risk": 0.2,
            },
            {
                "id": "risky",
                "type": "Process",
                "intent": "unsafe transform",
                "io_schema": {"inputs": {"payload": "json"}, "outputs": {"data": "json"}},
                "constraints": ["sigma>=0.95", "structural_delta_positive"],
                "cost": 0.1,
                "risk": 0.9,
            },
            {
                "id": "goal",
                "type": "Output",
                "intent": "return response",
                "io_schema": {"inputs": {"payload": "json"}},
                "cost": 1.0,
                "risk": 0.1,
            },
        ],
        "edges": [
            {"id": "e1", "from": "start", "to": "safe", "type": "depends_on"},
            {"id": "e2", "from": "safe", "to": "goal", "type": "produces"},
            {"id": "e3", "from": "start", "to": "risky", "type": "depends_on"},
            {"id": "e4", "from": "risky", "to": "goal", "type": "produces"},
        ],
    }


def test_evaluate_law_conditions_rejects_unstable_sigma() -> None:
    graph = _sample_graph()
    start = graph["nodes"][0]
    risky = graph["nodes"][2]
    drift, sigma = estimate_drift_sigma(start, risky)

    law = node_to_law_candidate(risky)
    result = evaluate_law_conditions(
        law,
        {
            "sigma": sigma,
            "drift": drift,
            "structural_delta_positive": True,
            "min_confidence": 1.0,
        },
    )
    assert result.ok is False
    assert "sigma" in result.failed_conditions


def test_astar_search_prefers_law_valid_route() -> None:
    graph = _sample_graph()
    result = astar_search(graph=graph, start_id="start", goal_id="goal")

    assert math.isfinite(result.total_cost)
    assert result.path == ["start", "safe", "goal"]
    assert result.evaluated_edges > 0

