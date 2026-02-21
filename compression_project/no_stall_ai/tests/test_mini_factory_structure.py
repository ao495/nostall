from __future__ import annotations

from no_stall_ai.no_stall.mini_factory import MiniFactory


def _graph_safe() -> dict:
    return {
        "nodes": [
            {"id": "start", "type": "Input", "intent": "in", "cost": 1.0, "risk": 0.1},
            {
                "id": "mid",
                "type": "Process",
                "intent": "safe-mid",
                "constraints": ["sigma>=0.4", "structural_delta_positive"],
                "cost": 1.0,
                "risk": 0.2,
            },
            {"id": "goal", "type": "Output", "intent": "out", "cost": 1.0, "risk": 0.1},
        ],
        "edges": [
            {"id": "e1", "from": "start", "to": "mid", "type": "depends_on"},
            {"id": "e2", "from": "mid", "to": "goal", "type": "produces"},
        ],
        "start": "start",
        "goal": "goal",
    }


def _graph_risky() -> dict:
    return {
        "nodes": [
            {"id": "start", "type": "Input", "intent": "in", "cost": 0.1, "risk": 0.2},
            {
                "id": "mid",
                "type": "Process",
                "intent": "risky-mid",
                "constraints": ["sigma>=0.99", "structural_delta_positive"],
                "cost": 0.1,
                "risk": 0.95,
            },
            {"id": "goal", "type": "Output", "intent": "out", "cost": 0.1, "risk": 0.2},
        ],
        "edges": [
            {"id": "e1", "from": "start", "to": "mid", "type": "depends_on"},
            {"id": "e2", "from": "mid", "to": "goal", "type": "produces"},
        ],
        "start": "start",
        "goal": "goal",
    }


class SafeMini:
    name = "safe-mini"

    def build_structure(self, intent: str) -> dict:
        assert intent
        return _graph_safe()


class RiskyMini:
    name = "risky-mini"

    def build_structure(self, intent: str) -> dict:
        assert intent
        return _graph_risky()


def test_run_structure_factory_selects_best_route() -> None:
    factory = MiniFactory(learning_state={})
    best = factory.run_structure_factory("test-intent", [RiskyMini(), SafeMini()])

    assert best is not None
    assert best["mini_name"] == "safe-mini"
    assert best["route"].path == ["start", "mid", "goal"]
    assert best["route"].law_score > 0.0


def test_generate_structure_candidates_rejects_invalid_graph() -> None:
    factory = MiniFactory(learning_state={})
    invalid = {"nodes": [], "edges": []}
    try:
        factory.generate_structure_candidates(invalid, "x")
        assert False, "expected ValueError"
    except ValueError:
        pass
