from __future__ import annotations

from typing import Any, Mapping, MutableMapping


def inject_router_cause_into_step_context(
    context: MutableMapping[str, Any],
    router_info: Mapping[str, Any],
) -> MutableMapping[str, Any]:
    cause = str(router_info.get("dominant_cause") or router_info.get("router_dominant_cause") or "unknown")
    confidence = router_info.get("confidence")
    selected_mode = str(router_info.get("selected_mode") or router_info.get("router_selected_mode") or "")

    context["__router_dominant_cause__"] = cause
    context["__router_confidence__"] = confidence
    context["__router_selected_mode__"] = selected_mode

    # Backward-compatible keys for callers expecting non-prefixed names
    context.setdefault("router_dominant_cause", cause)
    context.setdefault("router_confidence", confidence)
    context.setdefault("router_selected_mode", selected_mode)
    return context

