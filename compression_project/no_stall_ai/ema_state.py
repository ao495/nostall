import json
from pathlib import Path

STATE_FILE = Path("ema_state.json")


def load_ema():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_ema(ema):
    STATE_FILE.write_text(json.dumps(ema, ensure_ascii=False, indent=2), encoding="utf-8")
