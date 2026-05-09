from __future__ import annotations

from typing import Any


HIGH_PERSISTENCE_THRESHOLD_V01 = 0.75


def evaluate_strategy_meta_stability_v01(rows: list[dict[str, Any]]) -> dict[str, Any]:
    assessment, reason = classify_strategy_meta_stability_v01(rows)
    return {
        "version": "strategy_meta_stability_evaluator_v01",
        "stability_assessment": assessment,
        "stability_reason": reason,
        "rows_used": len(rows),
        "dominant_strategy_persistence_points": extract_persistence_points_v01(rows),
        "drift_movements": extract_drift_movements_v01(rows),
        "diverging_counts": extract_diverging_counts_v01(rows),
    }


def classify_strategy_meta_stability_v01(rows: list[dict[str, Any]]) -> tuple[str, str]:
    if len(rows) < 2:
        return "insufficient_data", "fewer than two meta trend history rows"

    persistence_points = extract_persistence_points_v01(rows)
    drift_movements = extract_drift_movements_v01(rows)
    diverging_counts = extract_diverging_counts_v01(rows)

    if _is_unstable_v01(persistence_points, drift_movements, diverging_counts):
        return "unstable", "diverging signals increased or drift moved upward"

    if _is_highly_stable_v01(persistence_points, drift_movements, diverging_counts):
        return "highly_stable", "high persistence with sustained non-increasing drift"

    if _is_gradually_stabilizing_v01(persistence_points, drift_movements, diverging_counts):
        return "gradually_stabilizing", "persistence improves while drift avoids upward movement"

    return "unstable", "meta trend history is not stable enough"


def extract_persistence_points_v01(rows: list[dict[str, Any]]) -> list[float]:
    points: list[float] = []
    for row in rows:
        persistence = row.get("dominant_strategy_persistence")
        if not isinstance(persistence, dict):
            points.append(0.0)
            continue
        points.append(float(persistence.get("persistence_ratio") or 0.0))
    return points


def extract_drift_movements_v01(rows: list[dict[str, Any]]) -> list[str]:
    movements: list[str] = []
    for row in rows:
        movement = row.get("long_term_drift_movement")
        if not isinstance(movement, dict):
            movements.append("unknown")
            continue
        movements.append(str(movement.get("movement") or "unknown"))
    return movements


def extract_diverging_counts_v01(rows: list[dict[str, Any]]) -> list[int]:
    counts: list[int] = []
    for row in rows:
        frequency = row.get("meta_assessment_frequency")
        if not isinstance(frequency, dict):
            counts.append(0)
            continue
        counts.append(int(frequency.get("diverging") or 0))
    return counts


def _is_unstable_v01(
    persistence_points: list[float],
    drift_movements: list[str],
    diverging_counts: list[int],
) -> bool:
    diverging_increased = diverging_counts[-1] > diverging_counts[0]
    persistence_dropped = persistence_points[-1] < persistence_points[0]
    drift_increased = drift_movements[-1] == "increasing"
    return diverging_increased or (persistence_dropped and drift_increased)


def _is_highly_stable_v01(
    persistence_points: list[float],
    drift_movements: list[str],
    diverging_counts: list[int],
) -> bool:
    return (
        min(persistence_points) >= HIGH_PERSISTENCE_THRESHOLD_V01
        and all(movement in {"decreasing", "flat"} for movement in drift_movements)
        and max(diverging_counts) == 0
    )


def _is_gradually_stabilizing_v01(
    persistence_points: list[float],
    drift_movements: list[str],
    diverging_counts: list[int],
) -> bool:
    return (
        persistence_points[-1] >= persistence_points[0]
        and drift_movements[-1] in {"decreasing", "flat"}
        and diverging_counts[-1] <= diverging_counts[0]
    )
