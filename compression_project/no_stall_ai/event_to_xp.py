# event_to_xp.py
import json
from pathlib import Path
from time import time
from typing import Dict, Any

XP_DIR = Path("nostall-cursor/media/xp")
XP_LOG = XP_DIR / "xp_log.jsonl"
XP_STATE = XP_DIR / "xp_state.json"

DEFAULT_STATE = {"total": 0, "events": 0, "anticipation": 0.0, "stability": 0.0, "coherence": 0.0, "last_update": None}

def ensure_xp_dir() -> None:
    XP_DIR.mkdir(parents=True, exist_ok=True)
    if not XP_LOG.exists():
        XP_LOG.write_text("", encoding="utf-8")
    if not XP_STATE.exists():
        XP_STATE.write_text(json.dumps(DEFAULT_STATE, ensure_ascii=False), encoding="utf-8")

def write_xp_entry(event: Dict[str, Any]) -> None:
    ensure_xp_dir()
    with XP_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")

def record_trace_event(event: Dict[str, Any]) -> None:
    xp = {
        "event_id": f"trace:{event.get('via','unknown')}",
        "via": event.get("via", ""),
        "priority": 0.5,
        "xp": {"anticipation": 0.2, "stability": -0.1, "coherence": 0.1},
        "ts": int(time()),
    }
    write_xp_entry(xp)

def record_trace_status(status: Dict[str, Any]) -> None:
    xp = {
        "event_id": "trace_status",
        "status_phase": status.get("config") and "configured" or "pending",
        "xp": {"anticipation": 0.1, "stability": 0.05, "coherence": 0.0},
        "ts": int(time()),
    }
    write_xp_entry(xp)

def record_self_heal(action: str, notes: str) -> None:
    xp = {
        "event_id": f"self_heal:{action}",
        "notes": notes,
        "xp": {"anticipation": 0.3, "stability": 0.2, "coherence": 0.1},
        "ts": int(time()),
    }
    write_xp_entry(xp)
