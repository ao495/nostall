from __future__ import annotations

from no_stall_ai.no_stall import mini_evolution_manager as mem


class _DummySwarmManager:
    def __init__(self) -> None:
        self.count = 0

    def _create_clarify_mini(self, style: str, depth: int, suffix: str) -> str:
        self.count += 1
        return f"mini_{self.count}_{style}_{depth}_{suffix}"


def test_c5_explore_ratio_applies_to_kernel_mutation_rate(monkeypatch) -> None:
    mgr = mem.MiniEvolutionManager()
    monkeypatch.setattr(mgr, "get_candidates_for_elimination", lambda hours=24: ["a", "b", "c", "d"])
    monkeypatch.setattr(mgr, "get_candidates_for_replication", lambda hours=24: ["x1", "x2", "x3", "x4"])
    monkeypatch.setattr(
        mem,
        "_load_kernel_snapshot",
        lambda: {
            "law_bias": {"consistency_law": 0.0, "drift_correction_law": 0.0},
            "constraints": {},
            "rules": [],
            "explore_stabilize_ratio": {"explore": 0.9, "stabilize": 0.1},
        },
    )

    out = mgr.evolve_swarm(_DummySwarmManager(), hours=24)
    expected = float(mgr.evolution_config["replication_rate"]) * 0.9
    assert abs(float(out["kernel_mutation_rate"]) - expected) < 1e-9
    assert abs(float(out["explore_ratio"]) - 0.9) < 1e-9
