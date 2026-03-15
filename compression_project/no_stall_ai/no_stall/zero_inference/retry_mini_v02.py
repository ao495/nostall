from __future__ import annotations

from typing import Any, Dict


RETRY_MINI_V02_DEFAULT_WAIT_MS = 200


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _ensure_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def evaluate_retry_v02(
    action_result: Dict[str, Any],
    ui_before: Dict[str, Any],
    ui_after: Dict[str, Any],
    context: Dict[str, Any],
) -> Dict[str, Any]:
    if bool(_ensure_dict(action_result).get("success", False)):
        return {
            "should_retry": False,
            "reason": "action_success",
            "wait_ms": 0,
        }

    retry_count = _safe_int(context.get("retry_count", 0), 0)
    max_retries = _safe_int(context.get("max_retries", 1), 1)
    if retry_count >= max_retries:
        return {
            "should_retry": False,
            "reason": "retry_limit_reached",
            "wait_ms": 0,
        }

    before = _ensure_dict(ui_before)
    after = _ensure_dict(ui_after)

    before_tab = str(before.get("active_tab", "")).strip().lower()
    after_tab = str(after.get("active_tab", "")).strip().lower()
    before_visible = _safe_int(before.get("visible_target_count", 0), 0)
    after_visible = _safe_int(after.get("visible_target_count", 0), 0)

    if before_tab and before_tab == after_tab:
        return {
            "should_retry": True,
            "reason": "tab_no_state_change",
            "wait_ms": RETRY_MINI_V02_DEFAULT_WAIT_MS,
        }

    if before_visible == after_visible:
        return {
            "should_retry": True,
            "reason": "panel_no_transition",
            "wait_ms": RETRY_MINI_V02_DEFAULT_WAIT_MS,
        }

    return {
        "should_retry": False,
        "reason": "non_retryable_diff",
        "wait_ms": 0,
    }
