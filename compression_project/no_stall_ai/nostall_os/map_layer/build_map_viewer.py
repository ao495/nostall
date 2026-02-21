from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


BASE_DIR = Path(__file__).resolve().parent
MAP_PATH = BASE_DIR / "map_state.json"
OUT_PATH = BASE_DIR / "map_viewer_data.json"


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _clip(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def build_map_viewer() -> Path:
    with MAP_PATH.open("r", encoding="utf-8") as f:
        state = json.load(f)

    stable_points = set(str(x) for x in state.get("stable_points", []))
    nodes = state.get("nodes", {})
    nodes_out: List[Dict[str, Any]] = []
    if isinstance(nodes, dict):
        for node_id, node_info in nodes.items():
            node_name = str(node_id)
            if not isinstance(node_info, dict):
                node_info = {}
            nodes_out.append(
                {
                    "id": node_name,
                    "stable": node_name in stable_points,
                    "pass_count": _safe_int(node_info.get("pass_count"), 0),
                    "node_xp": _safe_int(node_info.get("node_xp"), 0),
                    "node_quality_score": _safe_float(node_info.get("node_quality_score"), 0.0),
                    "goal_proximity_score": _safe_float(node_info.get("goal_proximity_score"), 0.0),
                    "goal_distance_hops": node_info.get("goal_distance_hops"),
                    "node_importance_raw": _safe_float(node_info.get("node_importance_raw"), 0.0),
                    "node_importance_final": _safe_float(node_info.get("node_importance_final"), 0.0),
                    "node_importance": _safe_float(node_info.get("node_importance"), 0.0),
                    "danger_level": _safe_float(node_info.get("danger_level"), 0.0),
                }
            )

    danger = state.get("danger_zones", {})
    if not isinstance(danger, dict):
        danger = {}

    edges_out: List[Dict[str, Any]] = []
    paths = state.get("paths", {})
    if isinstance(paths, dict):
        for path_key, info in paths.items():
            if "->" not in str(path_key):
                continue
            frm, to = [x.strip() for x in str(path_key).split("->", 1)]
            if not isinstance(info, dict):
                info = {}
            xp = _safe_int(info.get("xp"), 0)
            success_rate = _safe_float(info.get("success_rate"), 0.0)
            danger_info = danger.get(str(path_key), {}) if isinstance(danger.get(str(path_key)), dict) else {}
            fail_count = _safe_int(danger_info.get("fail_count"), 0)
            drift_flag = bool(danger_info.get("drift", False))
            danger_level = _clip((fail_count / 10.0) + (0.35 if drift_flag else 0.0), 0.0, 1.0)
            xp_norm = _clip(xp / 10.0, 0.0, 1.0)
            visual_score = _clip((xp_norm * 0.5) + (success_rate * 0.4) - (danger_level * 0.8), -1.0, 1.0)
            row: Dict[str, Any] = {
                "route": str(path_key),
                "from": frm,
                "to": to,
                "xp": xp,
                "success_rate": success_rate,
                "danger": str(path_key) in danger,
                "danger_level": round(danger_level, 4),
                "visual_score": round(visual_score, 4),
            }
            if str(path_key) in danger and isinstance(danger[str(path_key)], dict):
                row.update(danger[str(path_key)])
            edges_out.append(row)

    weights = state.get("weights", {})
    if not isinstance(weights, dict):
        weights = {}
    weights_history = state.get("weights_history", [])
    if not isinstance(weights_history, list):
        weights_history = []
    reward_detail_history: List[Dict[str, float]] = []
    for h in weights_history:
        if not isinstance(h, dict):
            continue
        rd = h.get("reward_detail", {})
        if not isinstance(rd, dict):
            rd = {}
        reward_detail_history.append(
            {
                "success": _safe_float(rd.get("success"), 0.0),
                "goal_progress": _safe_float(rd.get("goal_progress"), 0.0),
                "goal_reached": _safe_float(rd.get("goal_reached"), 0.0),
                "runtime_eff": _safe_float(rd.get("runtime_eff"), 0.0),
                "drift_penalty": _safe_float(rd.get("drift_penalty"), 0.0),
                "failure_penalty": _safe_float(rd.get("failure_penalty"), 0.0),
            }
        )
    payload = {
        "nodes": nodes_out,
        "edges": edges_out,
        "goal": state.get("goal"),
        "weights": {
            "importance": _safe_float(weights.get("importance"), 1.0),
            "goal": _safe_float(weights.get("goal"), 0.5),
            "danger": _safe_float(weights.get("danger"), 0.8),
        },
        "weights_history": weights_history,
        "reward": _safe_float(
            state.get(
                "last_reward",
                (weights_history[-1].get("reward", 0.0) if weights_history else 0.0),
            ),
            0.0,
        ),
        "reward_detail_latest": (
            state.get("last_reward_detail")
            if isinstance(state.get("last_reward_detail"), dict)
            else (
                weights_history[-1].get("reward_detail", {}) if weights_history else {}
            )
        ),
        "reward_detail_history": reward_detail_history,
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return OUT_PATH


if __name__ == "__main__":
    print(build_map_viewer())
