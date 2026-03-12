from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class SandboxStateV01:
    sandbox_id: str
    name: str
    policy: Dict[str, float]
    score_weights: Dict[str, float]
    mutation_rate: float
    branch_count: int
    memory_best_scores: List[float] = field(default_factory=list)
    score_history: List[float] = field(default_factory=list)
    diversity_history: List[float] = field(default_factory=list)
    destruction_count: int = 0
    law_count: int = 0
    migration_count: int = 0
    last_event: str = "init"


def detect_stagnation_v01(score_history: List[float], window: int, min_improvement: float) -> bool:
    if window <= 1 or len(score_history) < window:
        return False
    segment = score_history[-window:]
    return (max(segment) - min(segment)) < float(min_improvement)


def detect_convergence_v01(diversity_history: List[float], window: int, min_diversity: float) -> bool:
    if window <= 1 or len(diversity_history) < window:
        return False
    return max(diversity_history[-window:]) < float(min_diversity)


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    total = sum(max(0.0, v) for v in weights.values())
    if total <= 0.0:
        n = max(1, len(weights))
        return {k: 1.0 / float(n) for k in weights.keys()}
    return {k: max(0.0, v) / total for k, v in weights.items()}


def apply_destruction_v01(state: SandboxStateV01, kind: str, rng: random.Random) -> str:
    kind = str(kind).strip().lower()
    if kind == "normal":
        state.mutation_rate = min(0.35, state.mutation_rate + 0.03)
        state.last_event = "destruction:light_mutation_boost"
    elif kind == "threshold_break":
        state.branch_count = min(24, state.branch_count + 4)
        state.mutation_rate = min(0.45, state.mutation_rate + 0.06)
        state.last_event = "destruction:threshold_break"
    elif kind == "memory_reset":
        state.memory_best_scores.clear()
        state.last_event = "destruction:memory_reset"
    elif kind == "weight_mutation":
        for key in state.score_weights.keys():
            state.score_weights[key] = _clamp01(state.score_weights[key] + rng.uniform(-0.25, 0.25))
        state.score_weights = _normalize_weights(state.score_weights)
        state.last_event = "destruction:weight_mutation"
    elif kind == "random_policy":
        state.policy = {k: rng.random() for k in state.policy.keys()}
        state.last_event = "destruction:random_policy"
    else:
        state.mutation_rate = min(0.40, state.mutation_rate + 0.04)
        state.last_event = "destruction:fallback"
    state.destruction_count += 1
    return state.last_event
