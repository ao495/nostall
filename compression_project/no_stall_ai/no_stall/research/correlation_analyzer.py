"""Correlation analyzer for API/Math/Behavior research lines."""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple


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
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _to_float(value: Any, default: float | None = None) -> float | None:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _date_key(ts: str) -> str:
    if not ts:
        return ""
    try:
        if ts.endswith("Z"):
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        else:
            dt = datetime.fromisoformat(ts)
        return dt.astimezone(timezone.utc).date().isoformat()
    except ValueError:
        return ts[:10]


def _mean(values: Iterable[float]) -> float:
    vals = list(values)
    if not vals:
        return 0.0
    return sum(vals) / len(vals)


def _group_mean(rows: List[Dict[str, Any]], value_getter) -> Dict[str, float]:
    grouped: Dict[str, List[float]] = defaultdict(list)
    for r in rows:
        ts = str(r.get("timestamp", ""))
        d = _date_key(ts)
        val = value_getter(r)
        if d and val is not None:
            grouped[d].append(float(val))
    return {d: _mean(vs) for d, vs in grouped.items() if vs}


def _api_daily(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    metrics_rows = []
    for r in rows:
        m = r.get("metrics", {}) if isinstance(r.get("metrics"), dict) else {}
        metrics_rows.append(
            {
                "timestamp": r.get("timestamp", ""),
                "api_rollback": 1.0 if bool(r.get("quality_gate", {}).get("rollback", False)) else 0.0,
                "api_cost_reduction": _to_float(m.get("cost_reduction_ratio"), None),
                "api_quality_delta": _to_float(m.get("quality_delta"), None),
                "api_semantic_difficulty": _to_float(m.get("semantic_difficulty"), None),
                "api_context_redundancy": _to_float(m.get("context_redundancy"), None),
            }
        )

    keys = [
        "api_rollback",
        "api_cost_reduction",
        "api_quality_delta",
        "api_semantic_difficulty",
        "api_context_redundancy",
    ]
    out: Dict[str, Dict[str, float]] = defaultdict(dict)
    for key in keys:
        gm = _group_mean(metrics_rows, lambda x, k=key: x.get(k))
        for d, v in gm.items():
            out[d][key] = v
    return dict(out)


def _math_daily(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    mapped = []
    for r in rows:
        mapped.append(
            {
                "timestamp": r.get("timestamp", ""),
                "math_halt_like_rate": 1.0 if bool(r.get("halt_like", False)) else 0.0,
                "math_exploration_depth": _to_float(r.get("exploration_depth"), None),
                "math_monotonic_increasing_rate": 1.0 if str(r.get("monotonicity")) == "increasing" else 0.0,
                "math_growth_exponential_rate": 1.0 if str(r.get("growth_pattern")) == "exponential" else 0.0,
            }
        )
    keys = [
        "math_halt_like_rate",
        "math_exploration_depth",
        "math_monotonic_increasing_rate",
        "math_growth_exponential_rate",
    ]
    out: Dict[str, Dict[str, float]] = defaultdict(dict)
    for key in keys:
        gm = _group_mean(mapped, lambda x, k=key: x.get(k))
        for d, v in gm.items():
            out[d][key] = v
    return dict(out)


def _behavior_daily(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    keys = [
        "latency",
        "drift_sensitivity",
        "retry_count",
        "reasoning_depth",
        "redundant_step_ratio",
        "outcome_variability",
    ]
    out: Dict[str, Dict[str, float]] = defaultdict(dict)
    for key in keys:
        gm = _group_mean(rows, lambda x, k=key: _to_float(x.get(k), None))
        for d, v in gm.items():
            out[d][f"beh_{key}"] = v
    return dict(out)


def _merge_daily(
    api_map: Dict[str, Dict[str, float]],
    math_map: Dict[str, Dict[str, float]],
    behavior_map: Dict[str, Dict[str, float]],
    join_mode: str,
) -> List[Dict[str, Any]]:
    api_dates = set(api_map.keys())
    math_dates = set(math_map.keys())
    beh_dates = set(behavior_map.keys())
    if join_mode == "inner":
        dates = sorted(api_dates & math_dates & beh_dates)
    else:
        dates = sorted(api_dates | math_dates | beh_dates)

    rows: List[Dict[str, Any]] = []
    for d in dates:
        row: Dict[str, Any] = {"date": d}
        row.update(api_map.get(d, {}))
        row.update(math_map.get(d, {}))
        row.update(behavior_map.get(d, {}))
        rows.append(row)
    return rows


def _numeric_columns(rows: List[Dict[str, Any]]) -> List[str]:
    cols = set()
    for r in rows:
        for k, v in r.items():
            if k == "date":
                continue
            if isinstance(v, (int, float)):
                cols.add(k)
    return sorted(cols)


def _pearson(x: List[float], y: List[float]) -> float | None:
    if len(x) < 3 or len(y) < 3 or len(x) != len(y):
        return None
    mx = sum(x) / len(x)
    my = sum(y) / len(y)
    vx = sum((a - mx) ** 2 for a in x)
    vy = sum((b - my) ** 2 for b in y)
    if vx <= 0 or vy <= 0:
        return None
    cov = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return cov / math.sqrt(vx * vy)


def _rank(values: List[float]) -> List[float]:
    pairs = sorted((v, i) for i, v in enumerate(values))
    ranks = [0.0] * len(values)
    i = 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        avg_rank = (i + j + 2) / 2.0
        for k in range(i, j + 1):
            ranks[pairs[k][1]] = avg_rank
        i = j + 1
    return ranks


def _spearman(x: List[float], y: List[float]) -> float | None:
    if len(x) < 3 or len(y) < 3 or len(x) != len(y):
        return None
    return _pearson(_rank(x), _rank(y))


def _pair_values(rows: List[Dict[str, Any]], a: str, b: str) -> Tuple[List[float], List[float]]:
    xs: List[float] = []
    ys: List[float] = []
    for r in rows:
        va = _to_float(r.get(a), None)
        vb = _to_float(r.get(b), None)
        if va is None or vb is None:
            continue
        xs.append(va)
        ys.append(vb)
    return xs, ys


def _compute_corr(rows: List[Dict[str, Any]], cols: List[str]) -> Dict[str, Dict[str, float | None]]:
    pearson: Dict[str, Dict[str, float | None]] = {c: {} for c in cols}
    spearman: Dict[str, Dict[str, float | None]] = {c: {} for c in cols}
    top_pairs: List[Dict[str, Any]] = []

    for i, a in enumerate(cols):
        for j, b in enumerate(cols):
            if i == j:
                pearson[a][b] = 1.0
                spearman[a][b] = 1.0
                continue
            xs, ys = _pair_values(rows, a, b)
            p = _pearson(xs, ys)
            s = _spearman(xs, ys)
            pearson[a][b] = p
            spearman[a][b] = s
            if i < j and p is not None and s is not None:
                top_pairs.append(
                    {
                        "feature_x": a,
                        "feature_y": b,
                        "pearson": p,
                        "spearman": s,
                        "abs_pearson": abs(p),
                        "sample_count": len(xs),
                    }
                )

    top_pairs.sort(key=lambda r: r["abs_pearson"], reverse=True)
    return {"pearson": pearson, "spearman": spearman, "top_pairs": top_pairs}


def analyze(
    api_jsonl: Path,
    math_jsonl: Path,
    behavior_jsonl: Path,
    join_mode: str,
    min_abs_pearson: float,
) -> Dict[str, Any]:
    api_rows = _read_jsonl(api_jsonl)
    math_rows = _read_jsonl(math_jsonl)
    beh_rows = _read_jsonl(behavior_jsonl)

    api_daily = _api_daily(api_rows)
    math_daily = _math_daily(math_rows)
    beh_daily = _behavior_daily(beh_rows)
    merged_rows = _merge_daily(api_daily, math_daily, beh_daily, join_mode=join_mode)
    cols = _numeric_columns(merged_rows)
    corr = _compute_corr(merged_rows, cols)

    filtered_pairs = [p for p in corr["top_pairs"] if p["abs_pearson"] >= min_abs_pearson]
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "config": {
            "api_jsonl": str(api_jsonl),
            "math_jsonl": str(math_jsonl),
            "behavior_jsonl": str(behavior_jsonl),
            "join_mode": join_mode,
            "min_abs_pearson": min_abs_pearson,
        },
        "counts": {
            "api_rows": len(api_rows),
            "math_rows": len(math_rows),
            "behavior_rows": len(beh_rows),
            "merged_daily_rows": len(merged_rows),
            "numeric_features": len(cols),
        },
        "features": cols,
        "merged_rows": merged_rows,
        "pearson": corr["pearson"],
        "spearman": corr["spearman"],
        "top_pairs": filtered_pairs,
        "top_pairs_all": corr["top_pairs"][:50],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze cross-line correlations for NoStall research.")
    parser.add_argument("--api-jsonl", default="no_stall/ab_test/ab_output.jsonl")
    parser.add_argument("--math-jsonl", default="no_stall/mini_math/mini_math_results.jsonl")
    parser.add_argument("--behavior-jsonl", default="no_stall/mini_behavior/mini_behavior_log.jsonl")
    parser.add_argument("--join-mode", choices=["inner", "outer"], default="outer")
    parser.add_argument("--min-abs-pearson", type=float, default=0.4)
    parser.add_argument("--output", default="no_stall/research/correlation_report.json")
    args = parser.parse_args()

    report = analyze(
        api_jsonl=Path(args.api_jsonl),
        math_jsonl=Path(args.math_jsonl),
        behavior_jsonl=Path(args.behavior_jsonl),
        join_mode=args.join_mode,
        min_abs_pearson=float(args.min_abs_pearson),
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"correlation_report={out}")
    print(json.dumps(report["counts"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
