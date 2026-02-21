import json
from pathlib import Path
from statistics import mean
from typing import Dict, Iterable, Optional

LOG_PATH_DEFAULT = Path("logs/phase_transition_log.ndjson")


def load_entries(log_path: Optional[Path] = None) -> Iterable[Dict[str, float]]:
    path = log_path or LOG_PATH_DEFAULT
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
                yield payload
            except Exception:
                continue


def bucket(values: Iterable[float]) -> Dict[str, float]:
    vals = sorted([v for v in values if v is not None])
    if not vals:
        return {}
    length = len(vals)
    return {
        "p25": vals[max(0, length // 4)],
        "p50": vals[length // 2],
        "p75": vals[min(length - 1, (length * 3) // 4)],
    }


def analyze_phase_boundaries(log_path: Optional[Path] = None) -> Dict[str, Dict[str, float]]:
    buckets = {
        "Explore": {"drift": [], "sigma": [], "law": []},
        "Refine": {"drift": [], "sigma": [], "law": []},
        "Stabilize": {"drift": [], "sigma": [], "law": []},
    }

    for entry in load_entries(log_path):
        phase = entry.get("phase")
        if phase not in buckets:
            continue
        buckets[phase]["drift"].append(entry.get("drift", 0.0))
        buckets[phase]["sigma"].append(entry.get("sigma", 0.0))
        buckets[phase]["law"].append(entry.get("law_density", 0.0))

    drift_high_suggest = bucket(buckets["Refine"]["drift"]).get("p75", 0.15)
    sigma_unstable_suggest = bucket(buckets["Explore"]["sigma"]).get("p25", 0.45)
    law_dense_suggest = bucket(buckets["Stabilize"]["law"]).get("p50", 0.20)

    return {
        "suggested_thresholds": {
            "drift_high": round(drift_high_suggest, 4),
            "sigma_unstable": round(sigma_unstable_suggest, 4),
            "law_dense": round(law_dense_suggest, 4),
        },
        "stats": {phase: {k: bucket(v) for k, v in data.items()} for phase, data in buckets.items()},
    }


if __name__ == "__main__":
    result = analyze_phase_boundaries()
    print(json.dumps(result, indent=2))
