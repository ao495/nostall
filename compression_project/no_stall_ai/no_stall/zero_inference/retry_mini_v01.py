from __future__ import annotations

from typing import Any, Dict


RETRY_MINI_DEFAULT_MAX_RETRIES = 1
RETRY_MINI_DEFAULT_WAIT_MS = 300


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _ensure_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def evaluate_retry_v01(action_result: Dict[str, Any], ui_state: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    if bool(_ensure_dict(action_result).get("success", False)):
        return {
            "should_retry": False,
            "reason": "action_success",
            "wait_ms": 0,
            "max_retries": 0,
        }

    retry_count = _safe_int(context.get("retry_count", 0), 0)
    max_retries = _safe_int(context.get("max_retries", RETRY_MINI_DEFAULT_MAX_RETRIES), RETRY_MINI_DEFAULT_MAX_RETRIES)
    if retry_count >= max_retries:
        return {
            "should_retry": False,
            "reason": "retry_limit_reached",
            "wait_ms": 0,
            "max_retries": max_retries,
        }

    error_type = str(_ensure_dict(action_result).get("error_type", "")).strip().lower()
    retryable_errors = {
        "not_visible",
        "not_interactable",
        "no_effect",
        "missing_confirm_button",
    }
    if error_type in retryable_errors:
        return {
            "should_retry": True,
            "reason": f"retryable_error:{error_type}",
            "wait_ms": RETRY_MINI_DEFAULT_WAIT_MS,
            "max_retries": max_retries,
        }

    return {
        "should_retry": False,
        "reason": f"non_retryable_error:{error_type or 'unknown'}",
        "wait_ms": 0,
        "max_retries": max_retries,
    }
