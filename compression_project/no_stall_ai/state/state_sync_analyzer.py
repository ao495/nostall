"""Helpers for reasoning about state synchronization readiness."""

from datetime import datetime
from typing import Any, Dict


def local_sync_ready(state: Dict[str, Any]) -> bool:
    if not isinstance(state, dict):
        return False
    history = state.get("context_sync_history")
    if isinstance(history, list) and history:
        return True
    return bool(state.get("local_sync_enabled", True))


def mark_api_disappear_candidates(state: Dict[str, Any], delta_flow: float, redundancy: float) -> None:
    if not isinstance(state, dict):
        return
    candidates = state.setdefault("api_disappear_candidates", [])
    threshold = float(state.get("api_disappear_threshold", 0.18))
    redundancy_limit = float(state.get("redundancy_threshold", 2.5))
    if delta_flow > threshold and redundancy < redundancy_limit:
        candidates.append(
            {
                "timestamp": datetime.now().isoformat(),
                "delta_flow": round(delta_flow, 4),
                "redundancy": round(redundancy, 4),
            }
        )
        state["api_disappear_candidates"] = candidates[-8:]
