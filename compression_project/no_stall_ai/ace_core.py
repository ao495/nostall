"""Adaptive Civilization Engine core (Explore-first)."""

from dataclasses import dataclass, field
import os
from typing import Dict, List


@dataclass
class Vector:
    components: Dict[str, float]

    def __add__(self, other: "Vector") -> "Vector":
        merged = {**self.components}
        for key, value in other.components.items():
            merged[key] = merged.get(key, 0.0) + value
        return Vector(merged)

    def scale(self, factor: float) -> "Vector":
        return Vector({k: v * factor for k, v in self.components.items()})


@dataclass
class ACECore:
    goal_vector: Vector = field(default_factory=lambda: Vector({"explore": 1.0}))
    mini_vector: Vector = field(default_factory=lambda: Vector({"diversity": 1.0}))
    civ_vector: Vector = field(default_factory=lambda: Vector({"flow_delta": 1.0}))
    weights: Dict[str, float] = field(default_factory=lambda: {"goal": 0.4, "mini": 0.3, "civ": 0.3})

    def update_vectors(self, goal: Dict[str, float], mini: Dict[str, float], civ: Dict[str, float]) -> None:
        self.goal_vector = Vector(goal)
        self.mini_vector = Vector(mini)
        self.civ_vector = Vector(civ)

    def compute_policy(self) -> Dict[str, float]:
        policy = Vector({})
        policy = policy + self.goal_vector.scale(self.weights["goal"])
        policy = policy + self.mini_vector.scale(self.weights["mini"])
        policy = policy + self.civ_vector.scale(self.weights["civ"])
        interpreted = self._interpret(policy.components)
        return interpreted

    def _interpret(self, combined: Dict[str, float]) -> Dict[str, float]:
        # Normalize inputs to 0-1 range
        normalized = {}
        total = sum(abs(v) for v in combined.values()) or 1.0
        for key, value in combined.items():
            normalized[key] = max(0.0, min(1.0, value / total))

        # Parallel depth is now widened for civilization-scale parallel exploration.
        # Defaults target 16-20 workers at runner-level (phases + depth) with hard cap in runner.
        parallel_floor = max(2, int(os.environ.get("NOSTALL_PARALLEL_DEPTH_FLOOR", "8")))
        parallel_span = max(1, int(os.environ.get("NOSTALL_PARALLEL_DEPTH_SPAN", "12")))
        parallel_depth = parallel_floor + int(normalized.get("diversity", 0.0) * parallel_span)

        policy = {
            "cycle_count": int(10 + normalized.get("explore", 0.0) * 10),
            "law_mutation_rate": min(1.0, 0.3 + normalized.get("mutation", 0.0) * 0.7),
            "parallel_depth": parallel_depth,
            "gen7_frequency": 1 + int(normalized.get("flow_delta", 0.0) * 3),
            "redundancy_target": 1.2 + normalized.get("redundancy", 0.0) * 0.4,
        }
        return policy
