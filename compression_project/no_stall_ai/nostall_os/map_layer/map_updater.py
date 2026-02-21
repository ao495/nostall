from __future__ import annotations

from collections import deque
from typing import Any, Dict, Iterable, List

from .map_router import load_map, save_map


def _safe_clip(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def _safe_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _ensure_node(nodes: Dict[str, Any], node_id: str) -> Dict[str, Any]:
    raw = nodes.get(node_id, {})
    if not isinstance(raw, dict):
        raw = {}
    row = {
        "pass_count": int(raw.get("pass_count", 0) or 0),
        "node_xp": int(raw.get("node_xp", 0) or 0),
        "node_quality_score": float(raw.get("node_quality_score", 0.0) or 0.0),
        "danger_level": float(raw.get("danger_level", 0.0) or 0.0),
        "goal_proximity_score": float(raw.get("goal_proximity_score", 0.0) or 0.0),
        "goal_distance_hops": raw.get("goal_distance_hops", None),
        "node_importance_raw": float(raw.get("node_importance_raw", 0.0) or 0.0),
        "node_importance_final": float(raw.get("node_importance_final", 0.0) or 0.0),
        "node_importance": float(raw.get("node_importance", 0.0) or 0.0),
    }
    nodes[node_id] = row
    return row


def _split_route(route: str) -> tuple[str, str]:
    if "->" not in route:
        return "", ""
    src, dst = route.split("->", 1)
    return src.strip(), dst.strip()


def _to_rows(parallel_results: Any) -> Iterable[Dict[str, Any]]:
    if isinstance(parallel_results, dict):
        return [parallel_results]
    if isinstance(parallel_results, list):
        return [r for r in parallel_results if isinstance(r, dict)]
    return []


def _build_adjacency(paths: Dict[str, Any]) -> Dict[str, List[str]]:
    g: Dict[str, List[str]] = {}
    for route in paths:
        src, dst = _split_route(str(route))
        if not src or not dst:
            continue
        g.setdefault(src, []).append(dst)
    return g


def _goal_distance(node_id: str, goal: str, adjacency: Dict[str, List[str]]) -> int | None:
    if not goal:
        return None
    if node_id == goal:
        return 0
    q = deque([(node_id, 0)])
    visited = {node_id}
    while q:
        cur, depth = q.popleft()
        for nxt in adjacency.get(cur, []):
            if nxt in visited:
                continue
            if nxt == goal:
                return depth + 1
            visited.add(nxt)
            q.append((nxt, depth + 1))
    return None


def update_map_from_parallel(parallel_results: Any) -> Dict[str, Any]:
    state = load_map()
    if not state:
        return {}

    nodes = state.get("nodes", {})
    if not isinstance(nodes, dict):
        nodes = {}
    paths = state.get("paths", {})
    if not isinstance(paths, dict):
        paths = {}
    danger_zones = state.get("danger_zones", {})
    if not isinstance(danger_zones, dict):
        danger_zones = {}
    weights = state.get("weights", {})
    if not isinstance(weights, dict):
        weights = {}
    weights = {
        "importance": float(weights.get("importance", 1.0) or 1.0),
        "goal": float(weights.get("goal", 0.5) or 0.5),
        "danger": float(weights.get("danger", 0.8) or 0.8),
    }
    weights_history = state.get("weights_history", [])
    if not isinstance(weights_history, list):
        weights_history = []
    goal_node = str(state.get("goal") or "")

    success_count = 0
    failure_count = 0
    drift_count = 0
    goal_hit_count = 0
    runtime_values: List[float] = []
    transitions: List[tuple[str, str]] = []

    for row in _to_rows(parallel_results):
        route = str(row.get("route") or "").strip()
        if not route:
            continue
        src, dst = _split_route(route)
        next_node = str(row.get("next_node") or dst or "")
        success = _safe_bool(row.get("success", False))
        drift = _safe_bool(row.get("drift", False))
        fail_reason = str(row.get("fail_reason") or "unknown")
        if drift:
            drift_count += 1

        if route not in paths or not isinstance(paths.get(route), dict):
            paths[route] = {"xp": 0, "success": 0, "fail": 0, "success_rate": 0.0}
        entry = paths[route]
        entry["xp"] = int(entry.get("xp", 0) or 0)
        entry["success"] = int(entry.get("success", 0) or 0)
        entry["fail"] = int(entry.get("fail", 0) or 0)

        if success:
            entry["xp"] += 1
            entry["success"] += 1
            success_count += 1
        else:
            entry["fail"] += 1
            failure_count += 1
            if route not in danger_zones or not isinstance(danger_zones.get(route), dict):
                danger_zones[route] = {"fail_count": 0, "drift": False, "last_fail_reason": ""}
            danger_zones[route]["fail_count"] = int(danger_zones[route].get("fail_count", 0) or 0) + 1
            danger_zones[route]["last_fail_reason"] = fail_reason
            if drift:
                danger_zones[route]["drift"] = True

        total = entry["success"] + entry["fail"]
        entry["success_rate"] = (entry["success"] / total) if total > 0 else 0.0
        paths[route] = entry

        if src:
            _ensure_node(nodes, src)
        if next_node:
            transitions.append((src, next_node))
            nd = _ensure_node(nodes, next_node)
            nd["pass_count"] += 1
            if success:
                nd["node_xp"] += 1
            if goal_node and next_node == goal_node and success:
                goal_hit_count += 1
        runtime_ms = row.get("runtime_ms", row.get("duration_ms", row.get("latency_ms")))
        if runtime_ms is not None:
            try:
                runtime_f = float(runtime_ms)
                if runtime_f > 0:
                    runtime_values.append(runtime_f)
            except (TypeError, ValueError):
                pass

    total_events = max(1, success_count + failure_count)
    success_ratio = success_count / total_events
    failure_ratio = failure_count / total_events
    goal_hit_ratio = goal_hit_count / total_events
    drift_ratio = drift_count / total_events

    def compute_danger_level(node_id: str) -> float:
        level = 0.0
        for path in paths:
            src, dst = _split_route(path)
            if src != node_id and dst != node_id:
                continue
            if path in danger_zones and isinstance(danger_zones[path], dict):
                dz = danger_zones[path]
                fc = int(dz.get("fail_count", 0) or 0)
                drift_flag = bool(dz.get("drift", False))
                base = fc / 10.0
                if drift_flag:
                    base += 0.35
                level = max(level, base)
        return _safe_clip(level, 0.0, 1.0)

    def compute_quality(node_id: str) -> float:
        vals: List[float] = []
        for path, pinfo in paths.items():
            src, dst = _split_route(path)
            if src == node_id or dst == node_id:
                vals.append(float(pinfo.get("success_rate", 0.0) or 0.0))
        if not vals:
            return 0.0
        return sum(vals) / len(vals)

    all_pass = [int(_ensure_node(nodes, n).get("pass_count", 0)) for n in nodes]
    all_xp = [int(_ensure_node(nodes, n).get("node_xp", 0)) for n in nodes]
    max_pass = max(all_pass) if all_pass else 1
    max_xp = max(all_xp) if all_xp else 1
    adjacency = _build_adjacency(paths)
    goal_progress_hits = 0
    goal_progress_total = 0
    for src, dst in transitions:
        if not src or not dst or not goal_node:
            continue
        src_dist = _goal_distance(src, goal_node, adjacency)
        dst_dist = _goal_distance(dst, goal_node, adjacency)
        if not isinstance(src_dist, int) or not isinstance(dst_dist, int):
            continue
        goal_progress_total += 1
        if dst_dist < src_dist:
            goal_progress_hits += 1
    goal_progress_ratio = (
        goal_progress_hits / goal_progress_total if goal_progress_total > 0 else 0.0
    )
    avg_runtime = sum(runtime_values) / len(runtime_values) if runtime_values else 0.0
    target_runtime_ms = 1500.0
    runtime_efficiency = (
        _safe_clip((target_runtime_ms - avg_runtime) / target_runtime_ms, -1.0, 1.0)
        if avg_runtime > 0
        else 0.0
    )
    reward_detail = {
        "success": 0.45 * success_ratio,
        "goal_progress": 0.25 * goal_progress_ratio,
        "goal_reached": 0.20 * goal_hit_ratio,
        "runtime_eff": 0.10 * runtime_efficiency,
        "drift_penalty": -0.35 * drift_ratio,
        "failure_penalty": -0.25 * failure_ratio,
    }
    reward = _safe_clip(sum(reward_detail.values()), -1.0, 1.0)
    learning_rate = 0.03
    weights["importance"] += learning_rate * reward + 0.01 * (success_ratio - 0.5)
    weights["goal"] += learning_rate * (goal_progress_ratio + goal_hit_ratio - 1.0) + 0.01 * reward
    weights["danger"] += learning_rate * (drift_ratio + failure_ratio - 0.6) - 0.01 * reward
    weights["importance"] = _safe_clip(weights["importance"], 0.1, 2.0)
    weights["goal"] = _safe_clip(weights["goal"], 0.1, 2.0)
    weights["danger"] = _safe_clip(weights["danger"], 0.1, 2.0)
    weights_history.append(
        {
            "importance": round(weights["importance"], 6),
            "goal": round(weights["goal"], 6),
            "danger": round(weights["danger"], 6),
            "reward": round(reward, 6),
            "reward_detail": {
                "success": round(reward_detail["success"], 6),
                "goal_progress": round(reward_detail["goal_progress"], 6),
                "goal_reached": round(reward_detail["goal_reached"], 6),
                "runtime_eff": round(reward_detail["runtime_eff"], 6),
                "drift_penalty": round(reward_detail["drift_penalty"], 6),
                "failure_penalty": round(reward_detail["failure_penalty"], 6),
            },
        }
    )
    weights_history = weights_history[-20:]

    for node_id in nodes:
        row = _ensure_node(nodes, node_id)
        pc = int(row.get("pass_count", 0) or 0)
        xp = int(row.get("node_xp", 0) or 0)
        quality = compute_quality(node_id)
        danger_level = compute_danger_level(node_id)
        pc_norm = (pc / max_pass) if max_pass > 0 else 0.0
        xp_norm = (xp / max_xp) if max_xp > 0 else 0.0
        raw_importance = _safe_clip(
            0.45 * pc_norm + 0.45 * xp_norm + 0.35 * quality - 0.30 * danger_level,
            0.0,
            1.0,
        )
        dist = _goal_distance(node_id, goal_node, adjacency)
        goal_proximity_score = 1.0 / (1.0 + dist) if isinstance(dist, int) and dist >= 0 else 0.0
        importance_final = _safe_clip(
            weights["importance"] * raw_importance
            + weights["goal"] * goal_proximity_score
            - weights["danger"] * danger_level,
            0.0,
            1.0,
        )
        row["node_quality_score"] = quality
        row["danger_level"] = danger_level
        row["goal_proximity_score"] = goal_proximity_score
        row["goal_distance_hops"] = dist if isinstance(dist, int) and dist >= 0 else None
        row["node_importance_raw"] = raw_importance
        row["node_importance_final"] = importance_final
        row["node_importance"] = importance_final

    state["nodes"] = nodes
    state["paths"] = paths
    state["danger_zones"] = danger_zones
    state["weights"] = weights
    state["weights_history"] = weights_history
    state["last_reward"] = reward
    state["last_reward_detail"] = reward_detail
    save_map(state)
    return state
