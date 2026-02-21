from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_CIV_STATE_JSON = Path("no_stall/reasoning/output/convergence_parallel_civilization_state_v20.json")
DEFAULT_COMPARE_JSON = Path("no_stall/reasoning/output/convergence_parallel_compare_v20.json")
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_parallel_civilization_insight_v21.json")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, _to_float(v, 0.0)))


def _severity_from_flags(flags: List[str]) -> str:
    if len(flags) >= 2:
        return "critical"
    if len(flags) == 1:
        return "watch"
    return "healthy"


def build_parallel_civilization_insight_v21(
    *,
    civilization_state_json: Path,
    compare_json: Path,
    output_json: Path,
) -> Path:
    state = _read_json(civilization_state_json)
    compare = _read_json(compare_json)

    branches = state.get("branches", {})
    if not isinstance(branches, dict):
        branches = {}
    rows = [v for v in branches.values() if isinstance(v, dict)]
    n = max(1, len(rows))

    trait_names = {
        str((r.get("traits", {}) or {}).get("name", "unknown"))
        for r in rows
        if isinstance(r.get("traits"), dict)
    }
    diversity_ratio = _clamp01(len(trait_names) / float(n))

    depth_ratio = sum(
        1.0
        for r in rows
        if isinstance(r.get("traits"), dict) and bool(r.get("traits", {}).get("depth_heavy", False))
    ) / float(n)
    reset_ratio = sum(
        1.0
        for r in rows
        if isinstance(r.get("traits"), dict) and bool(r.get("traits", {}).get("reset_heavy", False))
    ) / float(n)
    conservative_ratio = sum(
        1.0
        for r in rows
        if isinstance(r.get("traits"), dict) and bool(r.get("traits", {}).get("conservative", False))
    ) / float(n)
    newborn_ratio = sum(_to_float(r.get("runs", 0), 0.0) <= 0.0 for r in rows) / float(n)

    weights = [_clamp01(_to_float(r.get("weight", 0.5), 0.5)) for r in rows]
    weights_sorted = sorted(weights, reverse=True)
    top_weight = weights_sorted[0] if weights_sorted else 0.0
    second_weight = weights_sorted[1] if len(weights_sorted) > 1 else top_weight
    dominance_gap = max(0.0, top_weight - second_weight)

    total_selected = sum(int(_to_float(r.get("selected", 0), 0)) for r in rows)
    max_selected = max((int(_to_float(r.get("selected", 0), 0)) for r in rows), default=0)
    selection_concentration = (max_selected / float(total_selected)) if total_selected > 0 else 0.0

    generation = int(_to_float(state.get("generation", 0), 0))
    pop_size = int(_to_float(state.get("population_size", n), n))
    survivor_ids = (
        compare.get("civilization", {}).get("survivor_ids", [])
        if isinstance(compare.get("civilization"), dict)
        else []
    )
    survivor_count = len(survivor_ids) if isinstance(survivor_ids, list) else 0

    affinity = state.get("driver_affinity", {})
    affinity_driver_count = len(affinity) if isinstance(affinity, dict) else 0

    flags: List[str] = []
    if diversity_ratio < 0.35:
        flags.append("low_diversity")
    if max(depth_ratio, reset_ratio, conservative_ratio) >= 0.80:
        flags.append("over_specialized")
    if dominance_gap >= 0.30 or selection_concentration >= 0.70:
        flags.append("dominance_risk")
    if generation >= 10 and newborn_ratio <= 0.10:
        flags.append("stagnation_risk")

    status = _severity_from_flags(flags)

    if status == "healthy":
        recommendation = "keep_current_civilization_cycle"
    elif status == "watch":
        recommendation = "increase_mutation_or_survivor_diversity"
    else:
        recommendation = "force_diversity_reset_and_reduce_dominance"

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v2.1",
        "status": status,
        "flags": flags,
        "recommendation": recommendation,
        "metrics": {
            "generation": generation,
            "population_size": pop_size,
            "survivor_count": survivor_count,
            "diversity_ratio": diversity_ratio,
            "depth_heavy_ratio": depth_ratio,
            "reset_heavy_ratio": reset_ratio,
            "conservative_ratio": conservative_ratio,
            "newborn_ratio": newborn_ratio,
            "dominance_gap": dominance_gap,
            "selection_concentration": selection_concentration,
            "driver_affinity_count": affinity_driver_count,
        },
    }
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Build Parallel Civilization Insight (v2.1).")
    p.add_argument("--civilization-state-json", default=str(DEFAULT_CIV_STATE_JSON))
    p.add_argument("--compare-json", default=str(DEFAULT_COMPARE_JSON))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    args = p.parse_args()

    out = build_parallel_civilization_insight_v21(
        civilization_state_json=Path(args.civilization_state_json),
        compare_json=Path(args.compare_json),
        output_json=Path(args.output_json),
    )
    print(f"convergence_parallel_insight_json={out}")


if __name__ == "__main__":
    main()

