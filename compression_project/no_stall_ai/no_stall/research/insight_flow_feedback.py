"""Insight Flow Feedback controller (23rd line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                rows.append(payload)
    return rows


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _std(values: List[float]) -> float:
    if not values:
        return 0.0
    m = sum(values) / len(values)
    return (sum((x - m) ** 2 for x in values) / len(values)) ** 0.5


def _normalize_ratio(priority_rate: float, novelty_rate: float, repair_rate: float) -> Dict[str, float]:
    s = priority_rate + novelty_rate + repair_rate
    if s <= 0:
        return {"priority": 0.34, "novelty": 0.33, "repair": 0.33}
    return {
        "priority": priority_rate / s,
        "novelty": novelty_rate / s,
        "repair": repair_rate / s,
    }


def build_flow_profile(
    starmap: Dict[str, Any],
    drift_summary: Dict[str, Any],
    priority_json: Dict[str, Any],
    priority_ranked: List[Dict[str, Any]],
    generated_summary: Dict[str, Any],
    min_flow: int,
    max_flow: int,
) -> Dict[str, Any]:
    nodes = starmap.get("nodes", []) if isinstance(starmap.get("nodes"), list) else []
    total = max(1, len(nodes))

    count_growing = sum(1 for n in nodes if str(n.get("status", "")) == "GROWING")
    count_decline = sum(1 for n in nodes if str(n.get("status", "")) == "DECLINE")
    count_retired = sum(1 for n in nodes if str(n.get("status", "")) == "RETIRED")
    count_unlinked = sum(1 for n in nodes if str(n.get("status", "")) == "UNLINKED")

    decline_ratio = (count_decline + count_retired) / total
    growing_ratio = count_growing / total
    unlinked_ratio = count_unlinked / total

    density_list = [_safe_float(n.get("density"), 0.0) for n in nodes]
    density_std = _std(density_list)
    density_balance = 1.0 - (density_std / max(density_std, 1.0))
    density_balance = _clamp(density_balance, 0.0, 1.0)

    flow_rate = (
        0.40 * decline_ratio
        + 0.30 * unlinked_ratio
        + 0.20 * growing_ratio
        + 0.10 * density_balance
    )
    flow_rate = _clamp(flow_rate, 0.0, 1.0)

    generated_count = int(round(flow_rate * max_flow))
    generated_count = int(_clamp(generated_count, float(min_flow), float(max_flow)))

    priority_rate = max(0.05, growing_ratio * 0.7 + (1.0 - decline_ratio) * 0.3)
    novelty_rate = max(0.05, unlinked_ratio)
    repair_rate = max(0.05, decline_ratio)
    ratio = _normalize_ratio(priority_rate, novelty_rate, repair_rate)

    # Include a small stabilizer from previous generation count.
    prev_count = int(_safe_float(generated_summary.get("count"), 0.0))
    if prev_count > 0:
        smoothed = int(round((generated_count * 0.7) + (prev_count * 0.3)))
        generated_count = int(_clamp(float(smoothed), float(min_flow), float(max_flow)))

    state_label = "Balanced Mode"
    if decline_ratio > 0.6:
        state_label = "Recovery Mode"
    elif unlinked_ratio > 0.3:
        state_label = "Exploration Mode"
    elif growing_ratio > 0.3:
        state_label = "Growth Mode"
    elif density_balance < 0.4:
        state_label = "Convergence Mode"

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "flow_rate": round(flow_rate, 6),
        "generated_count": generated_count,
        "ratio": {
            "priority": round(ratio["priority"], 6),
            "novelty": round(ratio["novelty"], 6),
            "repair": round(ratio["repair"], 6),
        },
        "signal": {
            "decline_ratio": round(decline_ratio, 6),
            "growing_ratio": round(growing_ratio, 6),
            "unlinked_ratio": round(unlinked_ratio, 6),
            "density_balance": round(density_balance, 6),
        },
        "diagnosis": {
            "state": state_label,
            "node_count": len(nodes),
            "priority_count": len(priority_ranked),
            "top_cluster_count": len(priority_json.get("concept_clusters", {}))
            if isinstance(priority_json.get("concept_clusters"), dict)
            else 0,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate flow-control profile for insight injection.")
    parser.add_argument("--concept-starmap-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--insight-priority-json", default="no_stall/research/insight_priority.json")
    parser.add_argument("--insight-priority-ranked-jsonl", default="no_stall/research/insight_priority_ranked.jsonl")
    parser.add_argument("--generated-insights-summary-json", default="no_stall/research/generated_insights_summary.json")
    parser.add_argument("--output-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--min-flow", type=int, default=1)
    parser.add_argument("--max-flow", type=int, default=12)
    args = parser.parse_args()

    starmap = _read_json(Path(args.concept_starmap_json))
    drift_summary = _read_json(Path(args.law_drift_summary_json))
    priority_json = _read_json(Path(args.insight_priority_json))
    priority_ranked = _read_jsonl(Path(args.insight_priority_ranked_jsonl))
    generated_summary = _read_json(Path(args.generated_insights_summary_json))

    profile = build_flow_profile(
        starmap=starmap,
        drift_summary=drift_summary,
        priority_json=priority_json,
        priority_ranked=priority_ranked,
        generated_summary=generated_summary,
        min_flow=int(args.min_flow),
        max_flow=int(args.max_flow),
    )

    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"insight_flow_profile_json={out}")
    print(f"flow_rate={profile['flow_rate']}")
    print(f"generated_count={profile['generated_count']}")


if __name__ == "__main__":
    main()
