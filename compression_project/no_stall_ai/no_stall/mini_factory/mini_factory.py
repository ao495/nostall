import time
import uuid
import math
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional

from .base_template import MiniTemplate, MiniInstance
from .mini_registry import MiniRegistry
from .profile import OSModeProfile
from .template_loader import TemplateLoader
from .tuning_adapter import UltraMiniTuningAdapter, TuningParams
from no_stall_ai.no_stall.structure_astar import SearchResult, astar_search


def _load_kernel_policy_snapshot() -> dict[str, Any]:
    """Load current kernel recommendation/state for soft factory bias."""
    try:
        from no_stall_ai.no_stall.map_kernel.map_kernel_recommender import get_latest_recommendation
        from no_stall_ai.no_stall.map_kernel.map_kernel_state_manager import load_state

        rec = get_latest_recommendation() or {}
        state = load_state()
        return {
            "rules": list((state or {}).get("rules", []) or []),
            "constraints": dict((rec or {}).get("constraints", {}) or {}),
        }
    except Exception:
        return {"rules": [], "constraints": {}}


@dataclass
class ModeTuning:
    alignment_threshold: float
    trim_lower_bound: float
    trim_upper_bound: float
    misalignment_lower_bound: float
    trim_aggressiveness: float
    drift_sensitivity: float
    sigma_target: float
    selection_weight: float
    mutation_rate: float
    exploration_bias: float
    mode: str
    role: str


class MiniFactory:
    def __init__(
        self,
        learning_state: dict,
        config_root: Optional[Path] = None,
        structure_modes_path: Optional[Path] = None,
    ):
        self.tuning_adapter = UltraMiniTuningAdapter(learning_state)
        self.template_loader = TemplateLoader()
        self.registry = MiniRegistry()
        root = Path(__file__).resolve().parents[2]
        self.config_root = config_root or root / "configs" / "implementation"
        self.structure_modes_path = structure_modes_path or root / "no_stall" / "config" / "structure_modes.json"
        self._profile_cache: dict[str, OSModeProfile] = {}
        self._structure_modes = self._load_structure_modes()
        self._role_cursor = 0

    def _assign_role(self) -> str:
        # Keep 1:1:1 balance deterministically in creation order.
        roles = ("explorer", "stabilizer", "evaluator")
        role = roles[self._role_cursor % len(roles)]
        self._role_cursor += 1
        return role

    def profile_for(self, os_mode: str) -> OSModeProfile:
        key = (os_mode or "OS-A").upper()
        if key not in self._profile_cache:
            self._profile_cache[key] = OSModeProfile.load(key, self.config_root)
        return self._profile_cache[key]

    def _harmonize(self, base: TuningParams, profile: OSModeProfile) -> ModeTuning:
        aligned = max(
            base.alignment_threshold,
            profile.factory.get("alignment_threshold", base.alignment_threshold),
        )
        trim_lower = min(
            base.trim_lower_bound,
            profile.factory.get("trim_lower_bound", base.trim_lower_bound),
        )
        trim_upper = max(
            base.trim_upper_bound,
            profile.factory.get("trim_upper_bound", base.trim_upper_bound),
        )
        misalignment = max(
            base.misalignment_lower_bound,
            profile.factory.get("misalignment_lower_bound", base.misalignment_lower_bound),
        )
        return ModeTuning(
            alignment_threshold=aligned,
            trim_lower_bound=trim_lower,
            trim_upper_bound=trim_upper,
            misalignment_lower_bound=misalignment,
            trim_aggressiveness=profile.factory.get("trim_aggressiveness", 0.3),
            drift_sensitivity=profile.factory.get("drift_sensitivity", 0.25),
            sigma_target=profile.sigma_target,
            selection_weight=profile.selection_weight,
            mutation_rate=profile.mutation_rate,
            exploration_bias=profile.exploration_bias,
            mode=profile.mode,
            role=profile.role,
        )

    def create(
        self,
        template_name: str,
        os_mode: str = "OS-A",
        mini_id: Optional[str] = None,
    ) -> MiniInstance:
        template: MiniTemplate = self.template_loader.load(template_name)
        tuning_params = self.tuning_adapter.get_current_params()
        profile = self.profile_for(os_mode)
        harmonized = self._harmonize(tuning_params, profile)

        mini = template.instantiate(harmonized)
        kernel_policy = _load_kernel_policy_snapshot()

        mini.metadata = {
            "factory": "MiniFactory_v1",
            "template": template_name,
            "adaptive": True,
            "os_mode": profile.mode,
            "role": profile.role,
            "selection_weight": profile.selection_weight,
            "mutation_rate": profile.mutation_rate,
            "kernel_rules_count": len(kernel_policy.get("rules", [])),
            "created_at": time.time(),
            "mini_id": mini_id or str(uuid.uuid4()),
            "role": self._assign_role(),
            **getattr(mini, "metadata", {}),
        }
        mini.role = str(mini.metadata.get("role") or "explorer")
        mini.kernel_rules = list(kernel_policy.get("rules", []))
        mini.kernel_constraints = dict(kernel_policy.get("constraints", {}))

        mini.thresholds.update({
            "alignment_threshold": harmonized.alignment_threshold,
            "trim_lower_bound": harmonized.trim_lower_bound,
            "trim_upper_bound": harmonized.trim_upper_bound,
            "misalignment_limit": harmonized.misalignment_lower_bound,
            "trim_aggressiveness": harmonized.trim_aggressiveness,
            "drift_sensitivity": harmonized.drift_sensitivity,
            "sigma_target": harmonized.sigma_target,
            "mode": harmonized.mode,
            "role": harmonized.role,
        })

        self.registry.register(mini)
        return mini

    def generate_structure_candidates(self, mini: Any, intent: str) -> Mapping[str, Any]:
        """Generate structure graph from mini candidate.

        Required graph format:
        {
          "nodes": [...],
          "edges": [...],
          "start": "node-id",
          "goal": "node-id"
        }
        """
        if isinstance(mini, dict):
            graph = mini
        elif hasattr(mini, "build_structure") and callable(mini.build_structure):
            graph = mini.build_structure(intent)
        elif callable(mini):
            graph = mini(intent)
        else:
            raise ValueError("mini must be dict/callable/or expose build_structure(intent)")

        self._validate_structure_graph(graph)
        return graph

    def evaluate_structure_path(self, structure_graph: Mapping[str, Any]) -> SearchResult:
        """Evaluate structure graph by A* + Law + drift/sigma."""
        start = structure_graph.get("start")
        goal = structure_graph.get("goal")
        if not isinstance(start, str) or not start:
            raise ValueError("structure_graph.start must be non-empty string")
        if not isinstance(goal, str) or not goal:
            raise ValueError("structure_graph.goal must be non-empty string")
        return astar_search(graph=structure_graph, start_id=start, goal_id=goal)

    def score_structure_route(
        self,
        route: SearchResult,
        weights: Optional[Mapping[str, float]] = None,
        strategy_mode: Optional[str] = None,
    ) -> float:
        """Score route under structure-OS policy."""
        policy = self.resolve_structure_weights(strategy_mode=strategy_mode, overrides=weights)

        if not math.isfinite(route.total_cost):
            return -math.inf

        return (
            -route.total_cost * policy["cost"]
            + route.avg_sigma * policy["sigma"]
            + route.law_score * policy["law"]
        )

    def run_structure_factory(
        self,
        intent: str,
        minis: Iterable[Any],
        weights: Optional[Mapping[str, float]] = None,
        strategy_mode: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """Run structure-based candidate selection for multiple minis."""
        candidates: list[dict[str, Any]] = []
        for mini in minis:
            try:
                struct_graph = self.generate_structure_candidates(mini, intent)
                route = self.evaluate_structure_path(struct_graph)
            except Exception:
                continue

            if not route.path:
                continue

            score = self.score_structure_route(route, weights=weights, strategy_mode=strategy_mode)
            if not math.isfinite(score):
                continue

            candidates.append(
                {
                    "score": score,
                    "mini": mini,
                    "mini_name": getattr(mini, "name", mini.__class__.__name__),
                    "route": route,
                    "graph": struct_graph,
                    "strategy_mode": strategy_mode or self._structure_modes.get("default_mode", "structure_opt"),
                }
            )

        if not candidates:
            return None
        candidates.sort(key=lambda item: item["score"], reverse=True)
        return candidates[0]

    def select_best_from_registry(
        self,
        intent: str,
        weights: Optional[Mapping[str, float]] = None,
        strategy_mode: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """Select best mini from current MiniRegistry using structure factory."""
        minis = self.registry.list()
        if not minis:
            return None
        return self.run_structure_factory(
            intent=intent,
            minis=minis,
            weights=weights,
            strategy_mode=strategy_mode,
        )

    def resolve_structure_weights(
        self,
        strategy_mode: Optional[str] = None,
        overrides: Optional[Mapping[str, float]] = None,
    ) -> dict[str, float]:
        """Resolve scoring weights from strategy mode + optional overrides."""
        policy = {"cost": 0.5, "sigma": 0.3, "law": 0.2}
        modes = self._structure_modes.get("modes", {})
        default_mode = self._structure_modes.get("default_mode", "structure_opt")
        mode_name = strategy_mode or default_mode

        mode_weights = modes.get(mode_name)
        if isinstance(mode_weights, Mapping):
            for key in policy:
                if key in mode_weights:
                    policy[key] = float(mode_weights[key])

        if overrides:
            for key in policy:
                if key in overrides:
                    policy[key] = float(overrides[key])

        return policy

    @staticmethod
    def _validate_structure_graph(graph: Any) -> None:
        if not isinstance(graph, dict):
            raise ValueError("graph must be dict")
        for key in ("nodes", "edges", "start", "goal"):
            if key not in graph:
                raise ValueError(f"graph missing required key: {key}")
        if not isinstance(graph["nodes"], list):
            raise ValueError("graph.nodes must be list")
        if not isinstance(graph["edges"], list):
            raise ValueError("graph.edges must be list")

        ids = {
            node.get("id")
            for node in graph["nodes"]
            if isinstance(node, dict) and isinstance(node.get("id"), str)
        }
        if graph["start"] not in ids:
            raise ValueError("graph.start is not present in nodes")
        if graph["goal"] not in ids:
            raise ValueError("graph.goal is not present in nodes")

    def _load_structure_modes(self) -> dict[str, Any]:
        defaults = {
            "default_mode": "structure_opt",
            "modes": {
                "structure_opt": {"cost": 0.5, "sigma": 0.3, "law": 0.2},
            },
        }
        path = self.structure_modes_path
        if not path.exists():
            return defaults
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return defaults

        if not isinstance(data, dict):
            return defaults
        modes = data.get("modes")
        if not isinstance(modes, dict) or not modes:
            return defaults
        return data
