from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any, Dict


DEFAULT_STATE_PATH = Path("no_stall/map_kernel/map_kernel_state.json")
DEFAULT_LOG_PATH = Path("no_stall/map_kernel/map_kernel_log.jsonl")
DEFAULT_RECOMMEND_PATH = Path("no_stall/map_kernel/map_kernel_recommendation.json")


def _default_state() -> Dict[str, Any]:
    return {
        "version": "map-kernel-mvp-v1",
        "xp_field": {
            "cycle_stats": {
                "total_cycles": 0,
                "success_rate": 0.0,
                "avg_drift": 0.0,
                "avg_runtime_ms": 0.0,
                "avg_score": 0.0,
            },
            "mode_usage": {},
            "mini_success_rate": {},
            "drift_events": [],
            "law_activation_stats": {},
            "reward_detail_mix": {
                "success": 0.0,
                "goal_progress": 0.0,
                "goal_reached": 0.0,
                "runtime_eff": 0.0,
                "drift_penalty": 0.0,
                "failure_penalty": 0.0,
            },
        },
        "laws": {
            "drift_correction_law": {"weight": 1.0, "enabled": True},
            "consistency_law": {"weight": 1.0, "enabled": True},
            "mode_selection_law": {"weight": 1.0, "enabled": True},
            "future_attractor_law": {"weight": 1.0, "enabled": True},
            "cost_efficiency_law": {"weight": 1.0, "enabled": True},
        },
        "rules": [
            {"id": "r_drift_stabilize", "if": {"drift_gt": 0.35}, "then": {"next_mode": "stabilize"}},
            {"id": "r_cost_local", "if": {"cost_gt": 0.8}, "then": {"next_mode": "local_priority"}},
            {"id": "r_ambiguity_clarify", "if": {"ambiguity_gt": 0.6}, "then": {"next_mode": "clarify"}},
            {"id": "r_runtime_early_stop", "if": {"runtime_ms_gt": 12000}, "then": {"next_mode": "early_stop"}},
        ],
        "constraints": {
            "max_runtime_ms": 20000,
            "max_depth": 8,
            "max_cost": 1.0,
            "max_drift": 0.5,
            "forbidden_modes": [],
            "safety_rules": ["no_unsafe_action", "no_unbounded_retry"],
        },
        "explore_stabilize_ratio": {
            "explore": 0.5,
            "stabilize": 0.5,
        },
        "law_update_interval": 10,
        "attractor_forecast": {
            "last_state": "stability",
            "last_feedback": "",
            "history": [],
        },
        "_accumulators": {
            "success_count": 0,
            "drift_sum": 0.0,
            "runtime_sum": 0.0,
            "score_sum": 0.0,
            "reward_detail_sum": {
                "success": 0.0,
                "goal_progress": 0.0,
                "goal_reached": 0.0,
                "runtime_eff": 0.0,
                "drift_penalty": 0.0,
                "failure_penalty": 0.0,
            },
        },
    }


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", delete=False, dir=str(path.parent), encoding="utf-8") as tmp:
        tmp.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        tmp_path = Path(tmp.name)
    tmp_path.replace(path)


def load_state(path: Path | None = None) -> Dict[str, Any]:
    target = path or DEFAULT_STATE_PATH
    if not target.exists():
        state = _default_state()
        _atomic_write_json(target, state)
        return state
    try:
        obj = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        state = _default_state()
        _atomic_write_json(target, state)
        return state
    if not isinstance(obj, dict):
        state = _default_state()
        _atomic_write_json(target, state)
        return state
    return obj


def save_state(state: Dict[str, Any], path: Path | None = None) -> None:
    _atomic_write_json(path or DEFAULT_STATE_PATH, state)
