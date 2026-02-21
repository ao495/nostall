"""Notification utilities."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Mapping

_EVENT_ICONS = {
    "progress": "",
    "switch": "",
    "complete": "?",
    "system_error": "!!",
    "warning": "??",
}


def _format_ctx(ctx: Mapping[str, Any] | None) -> str:
    if not ctx:
        return ""
    keys = ["score", "route", "timestamp"]
    picked = {k: v for k, v in ctx.items() if k in keys and v is not None}
    if not picked:
        picked = {k: v for k, v in ctx.items() if v is not None}
    if not picked:
        return ""
    extra = " ".join(f"{k}={picked[k]}" for k in picked)
    return f" ({extra})" if extra else ""


def _post_webhook(url: str, payload: Mapping[str, Any]) -> None:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5):  # nosec B310
            pass
    except urllib.error.URLError:
        pass


def notify(event_type: str, message: str, ctx: Mapping[str, Any] | None = None) -> None:
    """Default notification hook that prints to stdout with simple styling."""

    icon = _EVENT_ICONS.get(event_type, "")
    prefix = f"{icon} " if icon else ""
    context_text = _format_ctx(ctx)
    line = f"{prefix}{message}{context_text}"
    print(line)

    webhook = os.environ.get("NOSTALL_WEBHOOK")
    if webhook:
        payload = {"text": line, "event": event_type, "context": dict(ctx or {})}
        _post_webhook(webhook, payload)
