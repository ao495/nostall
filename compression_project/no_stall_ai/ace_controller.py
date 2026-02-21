"""ACEController bridges ACECore with runner policies."""

import os
from typing import Dict, Any

from ace_core import ACECore


class ACEController:
    def __init__(self):
        self.core = ACECore()
        self.current_policy = None

    def build_goal_vector(self, goal_meta: Dict[str, Any]) -> Dict[str, float]:
        explore = goal_meta.get("innovation", 1.0)
        mutation = goal_meta.get("mutation_bias", 0.5)
        return {"explore": explore, "mutation": mutation}

    def build_mini_vector(self, mini_stats: Dict[str, Any]) -> Dict[str, float]:
        diversity = mini_stats.get("diversity", 1.0)
        fatigue = mini_stats.get("fatigue", 0.2)
        return {"diversity": diversity, "capacity": max(0.0, 1.0 - fatigue)}

    def build_civilization_vector(self, state: Dict[str, Any]) -> Dict[str, float]:
        flow_delta = max(state.get("flow_delta_peak", 0.1), 0.0)
        redundancy = state.get("redundancy", 1.0)
        law_growth = min(state.get("law_growth", 0.3), 1.0)
        return {"flow_delta": flow_delta, "redundancy": redundancy - 1.0, "mutation": law_growth}

    def update_vectors(self, goal_meta: Dict[str, Any], mini_stats: Dict[str, Any], state: Dict[str, Any]) -> None:
        goal = self.build_goal_vector(goal_meta)
        mini = self.build_mini_vector(mini_stats)
        civ = self.build_civilization_vector(state)
        self.core.update_vectors(goal, mini, civ)

    def compute_policy(self) -> Dict[str, Any]:
        self.current_policy = self.core.compute_policy()
        return self.current_policy

    def get_current_policy(self) -> Dict[str, Any]:
        return self.current_policy or {}

    def apply_policy_to_runner(self, runner: Any) -> None:
        policy = self.get_current_policy()
        if not policy:
            return

        max_parallel_depth = getattr(runner, "max_parallel_depth", None)
        if max_parallel_depth is None:
            max_workers = max(6, int(os.environ.get("NOSTALL_PARALLEL_MAX", "20")))
            max_parallel_depth = max(2, max_workers - 4)  # phases(4) + depth <= max workers

        policy_depth = int(policy.get("parallel_depth", getattr(runner, "parallel_depth", 2)))
        policy_depth = max(2, min(policy_depth, int(max_parallel_depth)))

        runner.max_cycles = policy.get("cycle_count", getattr(runner, "max_cycles", 10))
        runner.law_mutation_rate = policy.get("law_mutation_rate", getattr(runner, "law_mutation_rate", 0.1))
        runner.parallel_depth = policy_depth
        runner.gen7_interval = policy.get("gen7_interval", getattr(runner, "gen7_interval", 10))
        runner.redundancy_target = policy.get("redundancy_target", getattr(runner, "redundancy_target", 1.2))
