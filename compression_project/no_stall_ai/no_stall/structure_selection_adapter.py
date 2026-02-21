"""Adapters to apply structure-aware mini selection in runtime pipelines."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional

from no_stall_ai.no_stall.mini_factory import MiniFactory, select_best_mini_id


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@dataclass
class StructureMiniCandidate:
    metadata: dict[str, Any]
    name: str
    cost: float
    risk: float
    min_sigma: float

    def build_structure(self, intent: str) -> dict[str, Any]:
        del intent
        return {
            "nodes": [
                {"id": "start", "type": "Input", "intent": "task input", "cost": 0.2, "risk": 0.1},
                {
                    "id": "candidate",
                    "type": "Process",
                    "intent": f"execute {self.name}",
                    "constraints": [f"sigma>={self.min_sigma}", "structural_delta_positive"],
                    "cost": self.cost,
                    "risk": self.risk,
                },
                {"id": "goal", "type": "Output", "intent": "task output", "cost": 0.2, "risk": 0.1},
            ],
            "edges": [
                {"id": "e1", "from": "start", "to": "candidate", "type": "depends_on"},
                {"id": "e2", "from": "candidate", "to": "goal", "type": "produces"},
            ],
            "start": "start",
            "goal": "goal",
        }


def _candidate_from_status(mini: Mapping[str, Any], role: str) -> Optional[StructureMiniCandidate]:
    mini_id = str(mini.get("mini_id") or "").strip()
    if not mini_id:
        return None
    base_score = _safe_float(mini.get("score"), 0.0)
    load = _safe_float(mini.get("load"), 0.0)
    # score high -> risk/cost down, load high -> risk/cost up
    risk = _clamp01(0.65 - min(max(base_score, 0.0), 1.0) * 0.45 + min(max(load, 0.0), 1.0) * 0.25)
    cost = max(0.2, 1.0 + max(load, 0.0))
    min_sigma = 0.55 if role in {"reviewer", "optimizer"} else 0.50
    return StructureMiniCandidate(
        metadata={"mini_id": mini_id},
        name=mini_id,
        cost=cost,
        risk=risk,
        min_sigma=min_sigma,
    )


def select_best_status_mini_id(
    minis: Iterable[Mapping[str, Any]],
    role: str,
    strategy_mode: str,
    intent: str,
) -> Optional[str]:
    factory = MiniFactory(learning_state={})
    for mini in minis:
        candidate = _candidate_from_status(mini, role)
        if candidate is not None:
            factory.registry.register(candidate)
    return select_best_mini_id(
        factory=factory,
        intent=intent,
        strategy_mode=strategy_mode,
    )


def select_best_generated_mode(
    generated_mode_minis: Mapping[str, Mapping[str, Any]],
    strategy_mode: str,
    intent: str,
) -> Optional[dict[str, Any]]:
    """Pick best generated mini across OS modes.

    Returns {
      "mode": str, "mini_name": str, "mini_id": str,
      "structure_result": {
          "avg_sigma": float,
          "law_score": float,
          "cost": float,
          "drift_after": float,
          "success": bool
      }
    }
    """
    factory = MiniFactory(learning_state={})
    candidate_index: dict[str, dict[str, Any]] = {}
    for mode, mini_map in generated_mode_minis.items():
        if not isinstance(mini_map, Mapping):
            continue
        for mini_name, mini in mini_map.items():
            metadata = getattr(mini, "metadata", {}) if mini is not None else {}
            mini_id = str(metadata.get("mini_id") or "").strip()
            if not mini_id:
                continue
            thresholds = getattr(mini, "thresholds", {}) if mini is not None else {}
            risk = _clamp01(_safe_float(thresholds.get("drift_sensitivity"), 0.25) + 0.1)
            cost = max(0.2, _safe_float(thresholds.get("trim_aggressiveness"), 0.3) + 0.7)
            min_sigma = _clamp01(_safe_float(thresholds.get("sigma_target"), 0.6))
            candidate = StructureMiniCandidate(
                metadata={"mini_id": mini_id},
                name=f"{mode}:{mini_name}",
                cost=cost,
                risk=risk,
                min_sigma=max(0.4, min_sigma),
            )
            factory.registry.register(candidate)
            candidate_index[mini_id] = {"mode": mode, "mini_name": mini_name, "mini_id": mini_id}

    selected = factory.select_best_from_registry(
        intent=intent,
        strategy_mode=strategy_mode,
    )
    if not selected:
        return None
    mini = selected.get("mini")
    meta = getattr(mini, "metadata", {}) if mini is not None else {}
    selected_id = str(meta.get("mini_id") or "")
    if not selected_id:
        selected_id = str(selected.get("mini_name") or "")
    base = candidate_index.get(selected_id)
    if not base:
        return None
    route = selected.get("route")
    avg_sigma = _safe_float(getattr(route, "avg_sigma", None), 0.0)
    law_score = _safe_float(getattr(route, "law_score", None), 0.0)
    total_cost = _safe_float(getattr(route, "total_cost", None), 0.0)
    success = bool(getattr(route, "path", []))
    # Current structure route does not emit explicit drift_after, approximate from sigma.
    drift_after = _clamp01(1.0 - avg_sigma)
    base["structure_result"] = {
        "avg_sigma": avg_sigma,
        "law_score": law_score,
        "cost": total_cost,
        "drift_after": drift_after,
        "success": success,
        "path": list(getattr(route, "path", []) or []),
    }
    base["structure_graph"] = selected.get("graph")
    base["structure_route"] = {
        "path": list(getattr(route, "path", []) or []),
        "total_cost": total_cost,
        "avg_sigma": avg_sigma,
        "law_score": law_score,
    }
    return base
