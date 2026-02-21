import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

STATE_FILE = Path("mini_sleep_state.json")
TIMEOUT_THRESHOLD = 2
LOW_EMA_THRESHOLD = 0.25
LOW_EMA_STREAK = 3


def load_state() -> dict[str, dict]:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict[str, dict]) -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def update_mini(mini_id: str, ema_score: float, timed_out: bool, force_awake: bool = False) -> dict:
    state = load_state()
    record = state.setdefault(
        mini_id,
        {
            "sleeping": False,
            "timeout_streak": 0,
            "low_ema_streak": 0,
            "ema": ema_score,
            "last_seen": datetime.now(timezone.utc).isoformat(),
            "sleeping_since": None,
        },
    )

    if force_awake:
        record["sleeping"] = False
        record["timeout_streak"] = 0
        record["low_ema_streak"] = 0
    else:
        record["timeout_streak"] = record["timeout_streak"] + 1 if timed_out else 0
        if ema_score < LOW_EMA_THRESHOLD:
            record["low_ema_streak"] += 1
        else:
            record["low_ema_streak"] = 0

        if not record["sleeping"]:
            if record["timeout_streak"] >= TIMEOUT_THRESHOLD or record["low_ema_streak"] >= LOW_EMA_STREAK:
                record["sleeping"] = True
                record["sleeping_since"] = datetime.now(timezone.utc).isoformat()

    record["ema"] = ema_score
    record["last_seen"] = datetime.now(timezone.utc).isoformat()

    save_state(state)
    return record


def wake_mini(mini_id: str) -> None:
    state = load_state()
    record = state.setdefault(
        mini_id,
        {
            "sleeping": False,
            "timeout_streak": 0,
            "low_ema_streak": 0,
            "ema": 0.0,
            "last_seen": datetime.now(timezone.utc).isoformat(),
            "sleeping_since": None,
        },
    )
    record["sleeping"] = False
    record["timeout_streak"] = 0
    record["low_ema_streak"] = 0
    record["sleeping_since"] = None
    save_state(state)


def awake_minis(mini_ids: Iterable[str]) -> None:
    for mini_id in mini_ids:
        wake_mini(mini_id)


def filter_awake(preferred: Iterable[str]) -> list[str]:
    state = load_state()
    awake = [mini for mini in preferred if not state.get(mini, {}).get("sleeping")]
    return awake if awake else list(preferred)


def post_run(top_contributors, ema_avg: dict[str, float], timed_out: bool) -> None:
    for contributor in top_contributors:
        mini_id = contributor.mini_id
        ema_score = ema_avg.get(mini_id, 0.0)
        update_mini(mini_id, ema_score, timed_out)
