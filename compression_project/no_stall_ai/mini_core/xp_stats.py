import json
from collections import defaultdict
from pathlib import Path

LOG = Path("xp_log.jsonl")


def xp_stats() -> dict[str, dict[str, float]]:
    total: dict[str, float] = defaultdict(float)
    count: dict[str, int] = defaultdict(int)

    if not LOG.exists():
        return {"total": {}, "avg": {}}

    for line in LOG.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        r = json.loads(line)
        mini_id = r["mini_id"]
        total[mini_id] += r["xp_delta"]
        count[mini_id] += 1

    avg = {mini: total[mini] / max(count[mini], 1) for mini in total}
    return {"total": dict(total), "avg": avg}
