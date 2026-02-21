"""Lightweight drift predictor (AR(1)+linear trend) for NoStall signals."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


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


def _series_from_health(rows: List[Dict[str, Any]], key: str) -> List[float]:
    vals: List[float] = []
    for r in rows:
        metrics = r.get("metrics", {}) if isinstance(r.get("metrics"), dict) else {}
        vals.append(_safe_float(metrics.get(key), 0.0))
    return vals


def _linear_slope(xs: List[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    t = list(range(n))
    mean_t = sum(t) / n
    mean_x = sum(xs) / n
    num = sum((t[i] - mean_t) * (xs[i] - mean_x) for i in range(n))
    den = sum((ti - mean_t) ** 2 for ti in t)
    if den <= 1e-9:
        return 0.0
    return num / den


def _ar1_next(xs: List[float]) -> float:
    # y_t = a + b * y_{t-1}
    n = len(xs)
    if n < 2:
        return xs[-1] if xs else 0.0
    x_prev = xs[:-1]
    x_curr = xs[1:]
    mean_prev = sum(x_prev) / len(x_prev)
    mean_curr = sum(x_curr) / len(x_curr)
    num = sum((x_prev[i] - mean_prev) * (x_curr[i] - mean_curr) for i in range(len(x_prev)))
    den = sum((v - mean_prev) ** 2 for v in x_prev)
    b = (num / den) if den > 1e-9 else 0.0
    a = mean_curr - b * mean_prev
    return a + b * xs[-1]


def build_forecast(health_events: List[Dict[str, Any]], anomaly_report: Dict[str, Any]) -> Dict[str, Any]:
    lineage_factor = _series_from_health(health_events, "lineage_factor")
    hyper_count = _series_from_health(health_events, "hyper_count")
    rejected_recent = _series_from_health(health_events, "rejected_recent")
    fail_count = [
        _safe_float((r.get("metrics") or {}).get("dashboard_total"), 0.0)
        - _safe_float((r.get("metrics") or {}).get("dashboard_fresh_count"), 0.0)
        for r in health_events
    ]

    next_lineage = _ar1_next(lineage_factor) + _linear_slope(lineage_factor)
    next_hyper = _ar1_next(hyper_count) + _linear_slope(hyper_count)
    next_reject = _ar1_next(rejected_recent) + _linear_slope(rejected_recent)
    next_fail = _ar1_next(fail_count) + _linear_slope(fail_count)

    anomaly_score = _safe_float(anomaly_report.get("anomaly_score"), 0.0)
    risk_score = 0.0
    risk_score += min(1.0, anomaly_score) * 0.45
    risk_score += min(1.0, max(0.0, next_reject / 3.0)) * 0.25
    risk_score += min(1.0, max(0.0, next_fail / 2.0)) * 0.20
    risk_score += min(1.0, max(0.0, abs(next_lineage - (lineage_factor[-1] if lineage_factor else 0.0)) / 0.05)) * 0.10
    risk_score = max(0.0, min(1.0, risk_score))

    if risk_score >= 0.70:
        risk_level = "red"
    elif risk_score >= 0.40:
        risk_level = "yellow"
    else:
        risk_level = "green"

    actions: List[str] = []
    if risk_level == "red":
        actions.append("Pause aggressive rule promotion for one cycle.")
        actions.append("Tighten lifecycle thresholds and inspect anomaly report.")
    elif risk_level == "yellow":
        actions.append("Lower lineage learning rate (k) temporarily.")
        actions.append("Watch reject and fail trends next cycle.")
    else:
        actions.append("Keep current schedule and continue monitoring.")

    return {
        "timestamp": _iso_now(),
        "risk_level": risk_level,
        "risk_score": round(risk_score, 6),
        "forecast": {
            "lineage_factor_next": round(next_lineage, 6),
            "hyper_count_next": round(next_hyper, 6),
            "rejected_recent_next": round(next_reject, 6),
            "fail_count_next": round(next_fail, 6),
        },
        "series_latest": {
            "lineage_factor": lineage_factor[-1] if lineage_factor else 0.0,
            "hyper_count": hyper_count[-1] if hyper_count else 0.0,
            "rejected_recent": rejected_recent[-1] if rejected_recent else 0.0,
            "fail_count": fail_count[-1] if fail_count else 0.0,
        },
        "recommendation": actions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Predict short-term drift risk from health/anomaly history.")
    parser.add_argument("--health-events", default="no_stall/research/health_events.jsonl")
    parser.add_argument("--anomaly-report", default="no_stall/research/anomaly_report.json")
    parser.add_argument("--out-json", default="no_stall/research/drift_forecast.json")
    args = parser.parse_args()

    health_events = _read_jsonl(Path(args.health_events))
    anomaly_report = _read_json(Path(args.anomaly_report))
    forecast = build_forecast(health_events, anomaly_report)

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(forecast, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"drift_forecast={out_json}")


if __name__ == "__main__":
    main()
