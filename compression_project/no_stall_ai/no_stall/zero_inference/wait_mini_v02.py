from __future__ import annotations

from typing import Any, Dict


def _ensure_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except Exception:
        return default


def evaluate_wait_v02(action: Dict[str, Any], ui_state: Dict[str, Any], goal_map: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    action_type = str(_ensure_dict(action).get("type", "")).lower()
    action_intent = str(_ensure_dict(action).get("action_intent", "")).lower()
    node_id = str(_ensure_dict(action).get("node_id", "")).lower()
    signals = _ensure_dict(ui_state)
    save_settings = _ensure_dict(signals.get("save_settings"))
    language_select = _ensure_dict(signals.get("language_select"))

    max_wait_ms = _safe_int(context.get("max_wait_ms", 1000), 1000)
    interval_ms = _safe_int(context.get("interval_ms", 100), 100)

    is_save_action = (
        action_type == "click"
        and (action_intent in {"save", "apply"} or node_id == "save_settings")
    )
    if not is_save_action and str(context.get("pre_step_type", "")).lower() == "save":
        is_save_action = True
    if not is_save_action:
        return {
            "should_wait": False,
            "reason": "not_save_action",
            "max_wait_ms": max_wait_ms,
            "interval_ms": interval_ms,
        }

    if not save_settings:
        return {
            "should_wait": False,
            "reason": "save_signal_missing",
            "max_wait_ms": max_wait_ms,
            "interval_ms": interval_ms,
        }

    save_visible = bool(save_settings.get("visible", False))
    save_enabled = bool(save_settings.get("enabled", False))
    select_ready = bool(language_select.get("visible", False)) and bool(language_select.get("enabled", False))

    if save_visible and not save_enabled and select_ready:
        goal_tokens = {
            str(x).lower() for x in _ensure_dict(goal_map.get("target", {})).get("node_hints", []) if str(x).strip()
        }
        if {"language", "japanese", "english", "german"}.intersection(goal_tokens):
            return {
                "should_wait": True,
                "reason": "save_disabled_pending_enable",
                "max_wait_ms": max_wait_ms,
                "interval_ms": interval_ms,
            }

    return {
        "should_wait": False,
        "reason": "not_waitable_v02",
        "max_wait_ms": max_wait_ms,
        "interval_ms": interval_ms,
    }


def is_wait_ready_v02(ui_state: Dict[str, Any], action: Dict[str, Any]) -> bool:
    action_type = str(_ensure_dict(action).get("type", "")).lower()
    action_intent = str(_ensure_dict(action).get("action_intent", "")).lower()
    node_id = str(_ensure_dict(action).get("node_id", "")).lower()
    if not (action_type == "click" and (action_intent in {"save", "apply"} or node_id == "save_settings")):
        return True

    signals = _ensure_dict(ui_state)
    save_settings = _ensure_dict(signals.get("save_settings"))
    return bool(save_settings.get("visible", False)) and bool(save_settings.get("enabled", False))
