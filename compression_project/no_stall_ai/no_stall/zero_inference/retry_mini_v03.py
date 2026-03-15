from __future__ import annotations

from typing import Any, Dict


RETRY_MINI_V03_DEFAULT_WAIT_MS = 200


def _ensure_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def _expected_tab_name(action: Dict[str, Any]) -> str:
    action = _ensure_dict(action)
    node_id = str(action.get("node_id", "")).strip().lower()
    if node_id.startswith("tab_"):
        return node_id.split("tab_", 1)[1]
    text = str(action.get("node_text", "")).strip().lower()
    if text:
        return text
    labels = _ensure_dict(action.get("node_semantic_labels"))
    aria = str(labels.get("aria_label", "")).strip().lower()
    if aria.endswith(" tab"):
        return aria[: -4].strip()
    return ""


def _is_tab_action(action: Dict[str, Any]) -> bool:
    action = _ensure_dict(action)
    node_id = str(action.get("node_id", "")).lower()
    if node_id.startswith("tab_"):
        return True
    labels = _ensure_dict(action.get("node_semantic_labels"))
    aria = str(labels.get("aria_label", "")).lower()
    text = str(action.get("node_text", "")).lower()
    return " tab" in f" {aria} " or aria.endswith(" tab") or " tab" in f" {text} "


def evaluate_retry_v03(
    action: Dict[str, Any],
    action_result: Dict[str, Any],
    ui_before: Dict[str, Any],
    ui_after: Dict[str, Any],
    context: Dict[str, Any],
) -> Dict[str, Any]:
    if not _is_tab_action(action) or str(_ensure_dict(action).get("type", "")).lower() != "click":
        return {
            "should_retry": False,
            "reason": "not_tab_action",
            "wait_ms": 0,
        }

    if not bool(_ensure_dict(action_result).get("ok", False)):
        return {
            "should_retry": False,
            "reason": "tab_click_not_executed",
            "wait_ms": 0,
        }

    retry_count = _safe_int(context.get("retry_count", 0), 0)
    max_retries = _safe_int(context.get("max_retries_tab", 1), 1)
    if retry_count >= max_retries:
        return {
            "should_retry": False,
            "reason": "retry_limit_reached_tab",
            "wait_ms": 0,
        }

    expected_tab = _expected_tab_name(action)
    before_status = str(_ensure_dict(ui_before).get("status_text", "")).strip().lower()
    after_status = str(_ensure_dict(ui_after).get("status_text", "")).strip().lower()
    after_tab = str(_ensure_dict(ui_after).get("active_tab", "")).strip().lower()

    if expected_tab:
        if expected_tab == after_tab:
            return {
                "should_retry": False,
                "reason": "tab_state_changed",
                "wait_ms": 0,
            }
        if expected_tab in after_status:
            return {
                "should_retry": False,
                "reason": "tab_status_changed",
                "wait_ms": 0,
            }
        return {
            "should_retry": True,
            "reason": "tab_target_not_reached",
            "wait_ms": RETRY_MINI_V03_DEFAULT_WAIT_MS,
        }

    if before_status == after_status:
        return {
            "should_retry": True,
            "reason": "tab_state_no_change_fallback",
            "wait_ms": RETRY_MINI_V03_DEFAULT_WAIT_MS,
        }

    return {
        "should_retry": False,
        "reason": "tab_status_changed_fallback",
        "wait_ms": 0,
    }
