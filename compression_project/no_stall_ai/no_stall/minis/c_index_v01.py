from __future__ import annotations

from typing import Any, Dict, List


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def compute_c_index_v01(cycle_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [r for r in cycle_records if isinstance(r, dict)]
    if not rows:
        return {
            "c_index": 0.0,
            "components": {
                "solve_rate": 0.0,
                "contradiction_resolved_rate": 0.0,
                "drift_improvement_rate": 0.0,
                "avg_confidence": 0.0,
            },
            "sample_count": 0,
        }

    solved = 0
    total = 0
    contradiction_improved = 0
    drift_improved = 0
    conf_values: List[float] = []
    for row in rows:
        solutions = row.get("solutions", [])
        if not isinstance(solutions, list):
            solutions = []
        total += len(solutions)
        for s in solutions:
            if not isinstance(s, dict):
                continue
            conf = _to_float(s.get("confidence", 0.0), 0.0)
            conf_values.append(conf)
            if conf >= 0.55:
                solved += 1

        before = row.get("before", {}) if isinstance(row.get("before"), dict) else {}
        after = row.get("after", {}) if isinstance(row.get("after"), dict) else {}
        if _to_float(after.get("drift_likelihood", 1.0), 1.0) < _to_float(before.get("drift_likelihood", 1.0), 1.0):
            drift_improved += 1
        if int(after.get("contradiction_count", 0) or 0) < int(before.get("contradiction_count", 0) or 0):
            contradiction_improved += 1

    solve_rate = (float(solved) / float(total)) if total > 0 else 0.0
    contradiction_resolved_rate = float(contradiction_improved) / float(len(rows))
    drift_improvement_rate = float(drift_improved) / float(len(rows))
    avg_confidence = (sum(conf_values) / float(len(conf_values))) if conf_values else 0.0
    c_index = (
        0.35 * solve_rate
        + 0.25 * contradiction_resolved_rate
        + 0.25 * drift_improvement_rate
        + 0.15 * avg_confidence
    )
    c_index = max(0.0, min(1.0, c_index))
    return {
        "c_index": c_index,
        "components": {
            "solve_rate": solve_rate,
            "contradiction_resolved_rate": contradiction_resolved_rate,
            "drift_improvement_rate": drift_improvement_rate,
            "avg_confidence": avg_confidence,
        },
        "sample_count": len(rows),
    }

