from __future__ import annotations

from typing import Any, Dict


WAIT_MINI_DEFAULT_WAIT_MS = 200
WAIT_MINI_MAX_WAIT_MS = 600


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _ensure_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def evaluate_wait_v01(action_result: Dict[str, Any], ui_state: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    if bool(_ensure_dict(action_result).get("success", False)):
        return {
            "should_wait": False,
            "wait_ms": 0,
            "reason": "action_success",
        }

    wait_count = _safe_int(context.get("wait_count", 0), 0)
    max_waits = _safe_int(context.get("max_waits", 1), 1)
    if wait_count >= max_waits:
        return {
            "should_wait": False,
            "wait_ms": 0,
            "reason": "wait_limit_reached",
        }

    error_type = str(_ensure_dict(action_result).get("error_type", "")).strip().lower()
    waitable_errors = {
        "not_visible",
        "not_interactable",
        "language_delay",
        "modal_transition",
    }
    if error_type in waitable_errors:
        return {
            "should_wait": True,
            "wait_ms": WAIT_MINI_DEFAULT_WAIT_MS,
            "reason": f"waitable_error:{error_type}",
        }

    return {
        "should_wait": False,
        "wait_ms": 0,
        "reason": f"non_waitable_error:{error_type or 'unknown'}",
    }
