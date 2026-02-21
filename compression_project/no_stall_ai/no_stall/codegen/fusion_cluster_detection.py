from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List, Mapping
import math


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return math.sqrt(dx * dx + dy * dy)


def detect_fusion_clusters(
    points: List[Mapping[str, Any]],
    min_samples: int = 3,
    eps: float = 0.18,
) -> Dict[str, Any]:
    # DBSCAN-like lightweight clustering in 2D (x, y)
    vectors: List[tuple[int, float, float]] = []
    for i, p in enumerate(points):
        x = _safe_float(p.get("x"))
        y = _safe_float(p.get("y"))
        if x is None or y is None:
            continue
        vectors.append((i, x, y))

    if not vectors:
        return {"clusters": []}

    visited = set()
    labels: Dict[int, int] = {}
    cluster_id = 0

    def region_query(idx: int, x: float, y: float) -> List[int]:
        out: List[int] = []
        pt = (x, y)
        for j, xx, yy in vectors:
            if _distance(pt, (xx, yy)) <= eps:
                out.append(j)
        return out

    for idx, x, y in vectors:
        if idx in visited:
            continue
        visited.add(idx)
        neighbors = region_query(idx, x, y)
        if len(neighbors) < max(1, int(min_samples)):
            labels[idx] = -1
            continue
        labels[idx] = cluster_id
        queue = list(neighbors)
        while queue:
            n_idx = queue.pop(0)
            if n_idx not in visited:
                visited.add(n_idx)
                nx = ny = None
                for j, xx, yy in vectors:
                    if j == n_idx:
                        nx, ny = xx, yy
                        break
                if nx is not None and ny is not None:
                    n_neighbors = region_query(n_idx, nx, ny)
                    if len(n_neighbors) >= max(1, int(min_samples)):
                        queue.extend([k for k in n_neighbors if k not in queue])
            if labels.get(n_idx, -1) == -1:
                labels[n_idx] = cluster_id
            if n_idx not in labels:
                labels[n_idx] = cluster_id
        cluster_id += 1

    grouped: Dict[int, List[Mapping[str, Any]]] = {}
    for i, p in enumerate(points):
        cid = labels.get(i, -1)
        if cid < 0:
            continue
        grouped.setdefault(cid, []).append(p)

    clusters = []
    for cid, rows in sorted(grouped.items(), key=lambda kv: kv[0]):
        xs = [_safe_float(r.get("x")) or 0.0 for r in rows]
        ys = [_safe_float(r.get("y")) or 0.0 for r in rows]
        counts = [_safe_float(r.get("count")) or 0.0 for r in rows]
        success_rates = [_safe_float(r.get("success_rate")) or 0.0 for r in rows]
        w_sum = sum(counts) if sum(counts) > 0 else float(len(rows))
        w_success = (
            sum((sr * c) for sr, c in zip(success_rates, counts))
            if sum(counts) > 0
            else sum(success_rates)
        )
        mode_counter = Counter(str(r.get("mode") or "unknown") for r in rows)
        cause_counter = Counter(str(r.get("cause") or "unknown") for r in rows)
        x_span = (max(xs) - min(xs)) if xs else 0.0
        y_span = (max(ys) - min(ys)) if ys else 0.0
        area = max(0.0001, x_span * y_span)
        density = float(len(rows)) / area
        clusters.append(
            {
                "cluster_id": f"c{cid}",
                "center": [
                    (sum(xs) / len(xs)) if xs else 0.0,
                    (sum(ys) / len(ys)) if ys else 0.0,
                ],
                "size": len(rows),
                "avg_success_rate": (w_success / w_sum) if w_sum > 0 else 0.0,
                "dominant_modes": [k for k, _ in mode_counter.most_common(3)],
                "dominant_causes": [k for k, _ in cause_counter.most_common(3)],
                "density": density,
            }
        )

    return {"clusters": clusters}
