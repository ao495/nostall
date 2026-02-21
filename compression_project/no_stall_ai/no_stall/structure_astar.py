"""A* search runner for structure graph with Law/drift/sigma checks."""

from __future__ import annotations

from dataclasses import dataclass
import heapq
import math
from typing import Any, Dict, Iterable, List, Mapping, MutableMapping, Optional, Tuple

from no_stall_ai.no_stall.structure_law_bridge import node_to_law_candidate


@dataclass(frozen=True)
class LawCheckResult:
    ok: bool
    warnings: List[str]
    failed_conditions: List[str]


@dataclass(frozen=True)
class SearchResult:
    path: List[str]
    total_cost: float
    avg_sigma: float
    law_score: float
    visited_count: int
    evaluated_edges: int


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _compare(lhs: Any, operator: str, rhs: Any) -> bool:
    if operator in {"=", "=="}:
        return lhs == rhs
    if operator == "!=":
        return lhs != rhs
    try:
        lv = float(lhs)
        rv = float(rhs)
    except (TypeError, ValueError):
        return False
    if operator == ">":
        return lv > rv
    if operator == ">=":
        return lv >= rv
    if operator == "<":
        return lv < rv
    if operator == "<=":
        return lv <= rv
    return False


def _io_alignment_score(node_from: Mapping[str, Any], node_to: Mapping[str, Any]) -> float:
    io_from = node_from.get("io_schema", {}) or {}
    io_to = node_to.get("io_schema", {}) or {}
    outputs = set((io_from.get("outputs") or {}).keys())
    inputs = set((io_to.get("inputs") or {}).keys())
    if not outputs and not inputs:
        return 1.0
    if not outputs or not inputs:
        return 0.0
    overlap = len(outputs & inputs)
    union = len(outputs | inputs)
    return overlap / union if union else 0.0


def estimate_drift_sigma(
    node_from: Mapping[str, Any],
    node_to: Mapping[str, Any],
) -> Tuple[float, float]:
    """Estimate transition drift/sigma from node properties."""
    risk_from = _clamp01(_safe_float(node_from.get("risk"), 0.5))
    risk_to = _clamp01(_safe_float(node_to.get("risk"), 0.5))
    mean_risk = (risk_from + risk_to) / 2.0

    io_align = _io_alignment_score(node_from, node_to)
    drift = _clamp01(0.7 * mean_risk + 0.3 * (1.0 - io_align))
    sigma = _clamp01(0.2 + 0.6 * io_align + 0.2 * (1.0 - drift))
    return drift, sigma


def evaluate_law_conditions(
    law_candidate: Mapping[str, Any],
    runtime_state: Mapping[str, Any],
) -> LawCheckResult:
    """Evaluate bridged law conditions against transition runtime state."""
    conditions = law_candidate.get("conditions", {}) or {}
    failed: List[str] = []
    warnings: List[str] = []

    for key, expected in conditions.items():
        if key == "_expr":
            expr_map = expected if isinstance(expected, Mapping) else {}
            for expr_key, expr_payload in expr_map.items():
                if expr_key not in runtime_state:
                    failed.append(expr_key)
                    continue
                payload = expr_payload if isinstance(expr_payload, Mapping) else {}
                op = str(payload.get("operator", "=="))
                rhs = payload.get("value")
                if not _compare(runtime_state.get(expr_key), op, rhs):
                    failed.append(expr_key)
            continue

        if key not in runtime_state:
            warnings.append(f"missing_state:{key}")
            continue
        if not _compare(runtime_state.get(key), "==", expected):
            failed.append(key)

    return LawCheckResult(ok=not failed, warnings=warnings, failed_conditions=failed)


def evaluate_edge_cost(
    node_from: Mapping[str, Any],
    node_to: Mapping[str, Any],
    law_result: LawCheckResult,
    drift: float,
    sigma: float,
) -> float:
    """Edge cost model used by A* search."""
    base = _safe_float(node_to.get("cost"), 1.0)
    if not law_result.ok:
        return math.inf
    penalty = drift * 2.0 + (1.0 - sigma) * 3.0
    constraint_penalty = len(law_result.warnings) * 1.5
    return base + penalty + constraint_penalty


def _build_graph_index(graph: Mapping[str, Any]) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]:
    nodes_list = graph.get("nodes") or []
    edges_list = graph.get("edges") or []

    nodes: Dict[str, Dict[str, Any]] = {}
    outgoing: Dict[str, List[Dict[str, Any]]] = {}
    for node in nodes_list:
        if not isinstance(node, dict):
            continue
        node_id = node.get("id")
        if isinstance(node_id, str) and node_id:
            nodes[node_id] = node
            outgoing.setdefault(node_id, [])
    for edge in edges_list:
        if not isinstance(edge, dict):
            continue
        src = edge.get("from")
        dst = edge.get("to")
        if src in nodes and dst in nodes:
            outgoing.setdefault(src, []).append(edge)
    return nodes, outgoing


def _heuristic(
    node_id: str,
    goal_id: str,
    nodes: Mapping[str, Mapping[str, Any]],
    hints: Optional[Mapping[str, float]] = None,
) -> float:
    if node_id == goal_id:
        return 0.0
    if hints and node_id in hints:
        return max(0.0, _safe_float(hints[node_id], 0.0))
    return max(0.0, _safe_float(nodes.get(node_id, {}).get("cost"), 1.0) * 0.1)


def astar_search(
    graph: Mapping[str, Any],
    start_id: str,
    goal_id: str,
    heuristic_hints: Optional[Mapping[str, float]] = None,
) -> SearchResult:
    """Run A* over structure graph with Law/drift/sigma-aware costing."""
    nodes, outgoing = _build_graph_index(graph)
    if start_id not in nodes:
        raise ValueError(f"start node not found: {start_id}")
    if goal_id not in nodes:
        raise ValueError(f"goal node not found: {goal_id}")

    g_score: MutableMapping[str, float] = {start_id: 0.0}
    came_from: Dict[str, str] = {}
    frontier: List[Tuple[float, str]] = [(0.0, start_id)]
    visited: set[str] = set()
    edge_eval_count = 0

    while frontier:
        _, current = heapq.heappop(frontier)
        if current in visited:
            continue
        visited.add(current)

        if current == goal_id:
            break

        for edge in outgoing.get(current, []):
            next_node_id = edge["to"]
            node_from = nodes[current]
            node_to = nodes[next_node_id]

            drift, sigma = estimate_drift_sigma(node_from, node_to)
            runtime_state = {
                "sigma": sigma,
                "drift": drift,
                "min_confidence": _safe_float(node_to.get("meta", {}).get("confidence"), 1.0),
                "structural_delta_positive": edge.get("meta", {}).get("structural_delta_positive", True),
                "redundancy_decreasing": edge.get("meta", {}).get("redundancy_decreasing", False),
            }
            law_candidate = node_to_law_candidate(node_to)
            law_result = evaluate_law_conditions(law_candidate, runtime_state)
            edge_cost = evaluate_edge_cost(node_from, node_to, law_result, drift, sigma)
            edge_eval_count += 1
            if not math.isfinite(edge_cost):
                continue

            tentative = g_score[current] + edge_cost
            if tentative >= g_score.get(next_node_id, math.inf):
                continue

            g_score[next_node_id] = tentative
            came_from[next_node_id] = current
            f_score = tentative + _heuristic(next_node_id, goal_id, nodes, heuristic_hints)
            heapq.heappush(frontier, (f_score, next_node_id))

    if goal_id not in g_score:
        return SearchResult(
            path=[],
            total_cost=math.inf,
            avg_sigma=0.0,
            law_score=0.0,
            visited_count=len(visited),
            evaluated_edges=edge_eval_count,
        )

    path = _reconstruct_path(came_from, start_id, goal_id)
    avg_sigma, law_score = summarize_route_quality(graph=graph, path=path)
    return SearchResult(
        path=path,
        total_cost=g_score[goal_id],
        avg_sigma=avg_sigma,
        law_score=law_score,
        visited_count=len(visited),
        evaluated_edges=edge_eval_count,
    )


def _reconstruct_path(came_from: Mapping[str, str], start_id: str, goal_id: str) -> List[str]:
    node = goal_id
    path: List[str] = [node]
    while node != start_id:
        parent = came_from.get(node)
        if parent is None:
            return []
        node = parent
        path.append(node)
    path.reverse()
    return path


def summarize_route_quality(graph: Mapping[str, Any], path: Iterable[str]) -> Tuple[float, float]:
    """Return (avg_sigma, law_score) on a resolved path."""
    nodes, outgoing = _build_graph_index(graph)
    route = list(path)
    if len(route) < 2:
        return 0.0, 0.0

    edge_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for src, edge_list in outgoing.items():
        for edge in edge_list:
            edge_map[(src, edge["to"])] = edge

    sigma_values: List[float] = []
    law_hits = 0
    law_total = 0
    for src, dst in zip(route[:-1], route[1:]):
        if src not in nodes or dst not in nodes:
            continue
        node_from = nodes[src]
        node_to = nodes[dst]
        edge = edge_map.get((src, dst), {"meta": {}})
        drift, sigma = estimate_drift_sigma(node_from, node_to)
        runtime_state = {
            "sigma": sigma,
            "drift": drift,
            "min_confidence": _safe_float(node_to.get("meta", {}).get("confidence"), 1.0),
            "structural_delta_positive": edge.get("meta", {}).get("structural_delta_positive", True),
            "redundancy_decreasing": edge.get("meta", {}).get("redundancy_decreasing", False),
        }
        law = node_to_law_candidate(node_to)
        law_result = evaluate_law_conditions(law, runtime_state)
        sigma_values.append(sigma)
        law_total += 1
        if law_result.ok:
            law_hits += 1

    if not sigma_values or law_total == 0:
        return 0.0, 0.0
    return sum(sigma_values) / len(sigma_values), law_hits / law_total
