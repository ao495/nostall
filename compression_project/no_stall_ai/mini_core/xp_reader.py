import json
from collections import defaultdict
from pathlib import Path

LOG_PATH = Path("xp_log.jsonl")


def load_xp_by_mini() -> dict[str, float]:
    per_mini: dict[str, float] = defaultdict(float)

    if not LOG_PATH.exists():
        return per_mini

    for line in LOG_PATH.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        record = json.loads(line)
        per_mini[record["mini_id"]] += record["xp_delta"]

    return per_mini
