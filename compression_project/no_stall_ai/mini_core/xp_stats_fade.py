import json
import math
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

XP_LOG = Path("xp_log.jsonl")
HISTORY = Path("orchestrator_history.jsonl")
LAMBDA = 1.0 / (24 * 3600)  # half-life ≈ 1 day


def _load_history() -> dict[str, dict]:
    hist: dict[str, dict] = {}
    if not HISTORY.exists():
        return hist

    for line in HISTORY.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        entry = json.loads(line)
        hist[entry.get("trace_ref")] = entry
    return hist


def _iso_to_epoch(iso: str) -> float:
    if iso.endswith("Z"):
        iso = iso[:-1]
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def faded_xp_stats(now: float | None = None) -> dict[str, dict[str, float]]:
    now = now or time.time()
    history = _load_history()

    total: dict[str, float] = defaultdict(float)
    count: dict[str, int] = defaultdict(int)

    if not XP_LOG.exists():
        return {"total": {}, "avg": {}}

    for line in XP_LOG.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        record = json.loads(line)
        mini = record["mini_id"]
        xp = record["xp_delta"]

        ts = _iso_to_epoch(record["ts"])
        age = max(0.0, now - ts)
        w_time = math.exp(-LAMBDA * age)

        contrib = float(record.get("contribution_ratio", 1.0))
        w_contrib = max(0.2, min(1.0, contrib))

        status = record.get("status")
        timed_out = record.get("timed_out", False)
        if status is None:
            hist = history.get(record.get("trace_ref"))
            if hist:
                status = hist.get("status")
                timed_out = hist.get("timed_out", False)

        w_fail = 0.5 if timed_out or (status and status != "success") else 1.0

        w = w_time * w_contrib * w_fail
        total[mini] += xp * w
        count[mini] += 1

    avg = {mini: total[mini] / max(count[mini], 1) for mini in total}
    return {"total": dict(total), "avg": avg}
