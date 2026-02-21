# xp_aggregator.py
import json
from pathlib import Path
from statistics import mean
from typing import Dict, Any

XP_DIR = Path("nostall-cursor/media/xp")
XP_LOG = XP_DIR / "xp_log.jsonl"
XP_STATE = XP_DIR / "xp_state.json"

def ensure_state() -> None:
    XP_DIR.mkdir(parents=True, exist_ok=True)
    if not XP_STATE.exists():
        XP_STATE.write_text(json.dumps({"total": 0, "events": 0, "anticipation": 0.0, "stability": 0.0, "coherence": 0.0, "last_update": None}, ensure_ascii=False), encoding="utf-8")

def aggregate_xp() -> Dict[str, Any]:
    ensure_state()
    entries = []
    if XP_LOG.exists():
        for line in XP_LOG.read_text(encoding="utf-8").splitlines():
            try:
                entries.append(json.loads(line))
            except Exception:
                continue
    if not entries:
        return json.loads(XP_STATE.read_text(encoding="utf-8"))
    total = len(entries)
    anticipation = mean([e.get("xp", {}).get("anticipation", 0.0) for e in entries])
    stability = mean([e.get("xp", {}).get("stability", 0.0) for e in entries])
    coherence = mean([e.get("xp", {}).get("coherence", 0.0) for e in entries])
    state = {
        "total": total,
        "events": total,
        "anticipation": round(anticipation, 3),
        "stability": round(stability, 3),
        "coherence": round(coherence, 3),
        "last_update": entries[-1].get("ts") if entries else None,
    }
    XP_STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return state
