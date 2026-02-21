from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


MAP_STATE_PATH = Path(__file__).resolve().parent / "map_state.json"


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def load_map(path: Optional[Path] = None) -> Dict[str, Any]:
    target = Path(path) if path else MAP_STATE_PATH
    if not target.exists():
        return {}
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_map(payload: Dict[str, Any], path: Optional[Path] = None) -> None:
    target = Path(path) if path else MAP_STATE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _split_route_key(route: str) -> Tuple[str, str]:
    if "->" not in route:
        return "", ""
    src, dst = route.split("->", 1)
    return src.strip(), dst.strip()


def _outgoing_paths(map_state: Dict[str, Any], current_node: str) -> List[Dict[str, Any]]:
    paths = map_state.get("paths", {})
    if not isinstance(paths, dict):
        return []

    rows: List[Dict[str, Any]] = []
    for route, meta in paths.items():
        if not isinstance(meta, dict):
            continue
        src, dst = _split_route_key(str(route))
        if src != current_node or not dst:
            continue
        rows.append(
            {
                "route": str(route),
                "next_node": dst,
                "xp": _safe_int(meta.get("xp"), 0),
                "success": _safe_int(meta.get("success"), 0),
                "fail": _safe_int(meta.get("fail"), 0),
            }
        )
    return rows


def choose_best_path(
    candidates: List[Dict[str, Any]],
    danger_zones: Dict[str, Any],
    nodes: Optional[Dict[str, Any]] = None,
    goal_node: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    if not candidates:
        return None

    node_map = nodes if isinstance(nodes, dict) else {}
    danger_map = danger_zones if isinstance(danger_zones, dict) else {}

    best: Optional[Dict[str, Any]] = None
    best_score = float("-inf")
    for c in candidates:
        route = str(c.get("route") or "")
        to_node = str(c.get("next_node") or "")

        xp = _safe_int(c.get("xp"), 0)
        xp_norm = _clip(xp / 10.0, 0.0, 1.0)

        success = _safe_int(c.get("success"), 0)
        fail = _safe_int(c.get("fail"), 0)
        success_rate = _safe_float(c.get("success_rate"), -1.0)
        if success_rate < 0:
            total = success + fail
            success_rate = (success / total) if total > 0 else 0.0
        success_rate = _clip(success_rate, 0.0, 1.0)

        danger_info = danger_map.get(route, {}) if isinstance(danger_map.get(route), dict) else {}
        fail_count = _safe_int(danger_info.get("fail_count"), fail)
        drift = bool(danger_info.get("drift", False))
        drift_rate = _clip(_safe_float(danger_info.get("drift_rate"), 0.0), 0.0, 1.0)
        if drift_rate > 0:
            danger_level = _clip(max(drift_rate, (fail_count / 10.0) + (0.35 if drift else 0.0)), 0.0, 1.0)
        elif route in danger_map and fail_count == 0 and not drift:
            # 危険フラグのみあるケースを強めに警戒
            danger_level = 1.0
        else:
            danger_level = _clip((fail_count / 10.0) + (0.35 if drift else 0.0), 0.0, 1.0)

        node_info = node_map.get(to_node, {}) if isinstance(node_map.get(to_node), dict) else {}
        importance = _clip(
            _safe_float(
                node_info.get("node_importance_final", node_info.get("node_importance", 0.0)),
                0.0,
            ),
            0.0,
            1.0,
        )

        score = 0.50 * xp_norm + 0.40 * success_rate - 0.60 * danger_level + 0.45 * importance
        if goal_node and to_node == goal_node:
            score += 0.25

        if score > best_score:
            best_score = score
            best = c

    return best


def _fallback_node(map_state: Dict[str, Any], current_node: str, goal: str) -> str:
    fallback = map_state.get("fallback", {})
    if isinstance(fallback, dict):
        if current_node == "test_run" and fallback.get("test_run_fail"):
            return str(fallback["test_run_fail"])
        if current_node == "build_code" and fallback.get("build_fail"):
            return str(fallback["build_fail"])

    stable = map_state.get("stable_points", [])
    if isinstance(stable, list) and stable:
        return str(stable[-1])

    if goal and goal != current_node:
        return goal
    return current_node


def get_next_node(
    current_node: str,
    goal: Optional[str] = None,
    map_path: Optional[Path] = None,
) -> str:
    map_state = load_map(map_path)
    if not map_state:
        return current_node

    goal_node = str(goal or map_state.get("goal") or current_node)
    if current_node == goal_node:
        return goal_node

    candidates = _outgoing_paths(map_state, current_node)
    best = choose_best_path(
        candidates,
        map_state.get("danger_zones", {}),
        nodes=map_state.get("nodes", {}),
        goal_node=goal_node,
    )
    if best and best.get("next_node"):
        return str(best["next_node"])

    return _fallback_node(map_state, current_node, goal_node)
