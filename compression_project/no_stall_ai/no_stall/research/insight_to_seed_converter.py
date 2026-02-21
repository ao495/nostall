"""Convert synthesized insights into normalized seed candidates."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _seed_id(signal: str, category: str, idx: int) -> str:
    s = f"{category}|{signal}|{idx}"
    return f"seed_{hashlib.sha1(s.encode('utf-8')).hexdigest()[:12]}"


def _normalize_item(category: str, item: Dict[str, Any], idx: int, snapshot: Dict[str, Any]) -> Dict[str, Any]:
    detail = str(item.get("detail", "")).strip()
    signal = str(item.get("type") or item.get("pattern") or detail or "unknown_signal")
    score = _safe_float(item.get("score"), 0.0)
    delta = 0.0
    trigger = "insight"

    if category == "trend_up":
        delta = 0.10 + min(0.15, score * 0.10)
        trigger = "positive_trend"
    elif category == "trend_down":
        delta = -0.10
        trigger = "negative_trend"
    elif category == "risk_flags":
        delta = -0.20
        trigger = "risk_flag"
    elif category == "emerging_patterns":
        delta = 0.08 + min(0.20, score * 0.15)
        trigger = "emerging_pattern"
    elif category == "action_recommendation":
        delta = -0.02
        trigger = "recommended_action"

    constraint: Dict[str, Any] = {
        "category": category,
        "health_status": snapshot.get("health_status"),
        "anomaly_risk": snapshot.get("anomaly_risk_level"),
        "drift_risk": snapshot.get("drift_risk_level"),
    }
    if "risk" in signal:
        constraint["requires_guard"] = True

    return {
        "seed_id": _seed_id(signal, category, idx),
        "signal": signal,
        "delta": round(delta, 6),
        "constraint": constraint,
        "trigger": trigger,
        "category": category,
        "detail": detail,
        "source": "insight_reverse_flow",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "raw": item,
    }


def build_seeds(insights: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    snapshot = ((insights.get("snapshot") or {}).get("daily_metrics")) or {}
    categories = [
        "trend_up",
        "trend_down",
        "risk_flags",
        "emerging_patterns",
        "action_recommendation",
    ]
    for category in categories:
        arr = insights.get(category, []) or []
        for idx, item in enumerate(arr):
            if isinstance(item, str):
                item = {"detail": item}
            if not isinstance(item, dict):
                continue
            out.append(_normalize_item(category, item, idx, snapshot))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert insight data to seed candidates.")
    parser.add_argument("--insight-json", default="no_stall/research/insights.json")
    parser.add_argument("--out-seeds-jsonl", default="no_stall/research/seed_candidates.jsonl")
    parser.add_argument("--out-summary-json", default="no_stall/research/seed_candidates_summary.json")
    args = parser.parse_args()

    insights = _read_json(Path(args.insight_json))
    seeds = build_seeds(insights)

    out_jsonl = Path(args.out_seeds_jsonl)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_jsonl.open("w", encoding="utf-8") as f:
        for seed in seeds:
            f.write(json.dumps(seed, ensure_ascii=False) + "\n")

    by_category: Dict[str, int] = {}
    for seed in seeds:
        k = seed.get("category", "unknown")
        by_category[k] = by_category.get(k, 0) + 1
    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source": args.insight_json,
        "seed_count": len(seeds),
        "by_category": by_category,
        "out_jsonl": str(out_jsonl),
    }
    Path(args.out_summary_json).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"seed_candidates_jsonl={out_jsonl}")
    print(f"seed_count={len(seeds)}")


if __name__ == "__main__":
    main()
