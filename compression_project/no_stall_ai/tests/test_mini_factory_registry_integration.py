from __future__ import annotations

from no_stall_ai.no_stall.mini_factory import MiniFactory, select_best_mini_id


class _RegistryMini:
    def __init__(self, mini_id: str, graph: dict, name: str) -> None:
        self.metadata = {"mini_id": mini_id}
        self._graph = graph
        self.name = name

    def build_structure(self, intent: str) -> dict:
        assert intent
        return self._graph


def _safe_graph() -> dict:
    return {
        "nodes": [
            {"id": "start", "type": "Input", "intent": "in", "cost": 1.0, "risk": 0.1},
            {
                "id": "mid",
                "type": "Process",
                "intent": "safe",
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


def _risky_graph() -> dict:
    return {
        "nodes": [
            {"id": "start", "type": "Input", "intent": "in", "cost": 0.2, "risk": 0.2},
            {
                "id": "mid",
                "type": "Process",
                "intent": "risky",
                "constraints": ["sigma>=0.99", "structural_delta_positive"],
                "cost": 0.2,
                "risk": 0.95,
            },
            {"id": "goal", "type": "Output", "intent": "out", "cost": 0.2, "risk": 0.2},
        ],
        "edges": [
            {"id": "e1", "from": "start", "to": "mid", "type": "depends_on"},
            {"id": "e2", "from": "mid", "to": "goal", "type": "produces"},
        ],
        "start": "start",
        "goal": "goal",
    }


def test_select_best_from_registry_uses_structure_scoring() -> None:
    factory = MiniFactory(learning_state={})
    good = _RegistryMini("mini-good", _safe_graph(), "good-mini")
    bad = _RegistryMini("mini-bad", _risky_graph(), "bad-mini")
    factory.registry.register(good)
    factory.registry.register(bad)

    best = factory.select_best_from_registry("registry-intent")
    assert best is not None
    assert best["mini"].metadata["mini_id"] == "mini-good"


def test_select_best_mini_id_returns_registered_id() -> None:
    factory = MiniFactory(learning_state={})
    factory.registry.register(_RegistryMini("mini-good", _safe_graph(), "good-mini"))
    best_id = select_best_mini_id(factory, "registry-intent")
    assert best_id == "mini-good"

