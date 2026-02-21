"""Detect anomalies from NoStall health/events and line outputs."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timedelta, timezone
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


def _recent_rows(rows: List[Dict[str, Any]], hours: float = 24.0 * 7) -> List[Dict[str, Any]]:
    lower = datetime.now(timezone.utc) - timedelta(hours=hours)
    out: List[Dict[str, Any]] = []
    for r in rows:
        ts = r.get("timestamp") or r.get("generated_utc")
        if not isinstance(ts, str):
            continue
        s = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if dt >= lower:
            out.append(r)
    return out


def _mean(xs: List[float], d: float = 0.0) -> float:
    return sum(xs) / len(xs) if xs else d


def _std(xs: List[float]) -> float:
    if not xs:
        return 0.0
    m = _mean(xs, 0.0)
    return (_mean([(x - m) ** 2 for x in xs], 0.0)) ** 0.5


def _ewma(xs: List[float], alpha: float = 0.4) -> List[float]:
    if not xs:
        return []
    out = [xs[0]]
    for x in xs[1:]:
        out.append(alpha * x + (1.0 - alpha) * out[-1])
    return out


def detect_anomaly(
    health_report: Dict[str, Any],
    health_events: List[Dict[str, Any]],
    lifecycle_data: Dict[str, Any],
    hyper_summary: Dict[str, Any],
) -> Dict[str, Any]:
    recent = _recent_rows(health_events, 24.0 * 7.0)
    metrics_series = [r.get("metrics", {}) if isinstance(r.get("metrics"), dict) else {} for r in recent]

    fail_series = [_safe_float(m.get("dashboard_total"), 0.0) - _safe_float(m.get("dashboard_fresh_count"), 0.0) for m in metrics_series]
    lineage_delta_series = [_safe_float(m.get("lineage_delta"), 0.0) for m in metrics_series]
    hyper_delta_series = [_safe_float(m.get("hyper_count_delta"), 0.0) for m in metrics_series]
    reject_series = [_safe_float(m.get("rejected_recent"), 0.0) for m in metrics_series]

    cur_metrics = health_report.get("metrics", {}) if isinstance(health_report.get("metrics"), dict) else {}
    cur_fail = _safe_float(cur_metrics.get("dashboard_total"), 0.0) - _safe_float(cur_metrics.get("dashboard_fresh_count"), 0.0)
    cur_lineage_delta = _safe_float(cur_metrics.get("lineage_delta"), 0.0)
    cur_hyper_delta = _safe_float(cur_metrics.get("hyper_count_delta"), 0.0)
    cur_reject = _safe_float(cur_metrics.get("rejected_recent"), 0.0)

    # FAST PATH anomalies
    fast_flags = {
        "missing_outputs": cur_fail > 0.0,
        "hyper_zero": _safe_float(cur_metrics.get("hyper_count"), 0.0) <= 0.0,
        "lifecycle_missing": not bool(lifecycle_data),
    }

    # SLOW PATH anomalies using z-score + EWMA
    f_mean, f_std = _mean(fail_series, 0.0), _std(fail_series)
    l_mean, l_std = _mean(lineage_delta_series, 0.0), _std(lineage_delta_series)
    h_mean, h_std = _mean(hyper_delta_series, 0.0), _std(hyper_delta_series)
    r_mean, r_std = _mean(reject_series, 0.0), _std(reject_series)
    z_fail = (cur_fail - f_mean) / f_std if f_std > 1e-9 else 0.0
    z_lineage = (cur_lineage_delta - l_mean) / l_std if l_std > 1e-9 else 0.0
    z_hyper = (cur_hyper_delta - h_mean) / h_std if h_std > 1e-9 else 0.0
    z_reject = (cur_reject - r_mean) / r_std if r_std > 1e-9 else 0.0

    ew_fail = _ewma(fail_series, alpha=0.5)
    ew_reject = _ewma(reject_series, alpha=0.5)
    ew_hyper = _ewma(hyper_delta_series, alpha=0.5)

    anomaly_score = 0.0
    anomaly_score += min(1.0, abs(z_fail) / 3.0) * 0.35
    anomaly_score += min(1.0, abs(z_reject) / 3.0) * 0.25
    anomaly_score += min(1.0, abs(z_hyper) / 3.0) * 0.20
    anomaly_score += min(1.0, abs(z_lineage) / 3.0) * 0.20
    if fast_flags["missing_outputs"]:
        anomaly_score += 0.30
    if fast_flags["hyper_zero"]:
        anomaly_score += 0.25
    anomaly_score = max(0.0, min(1.0, anomaly_score))

    if anomaly_score >= 0.70:
        risk = "red"
    elif anomaly_score >= 0.40:
        risk = "yellow"
    else:
        risk = "green"

    reco: List[str] = []
    if fast_flags["missing_outputs"]:
        reco.append("One or more dashboards are stale/missing. Verify upstream pipeline runs.")
    if fast_flags["hyper_zero"]:
        reco.append("Hyper count is zero. Review mix/hyper thresholds.")
    if z_reject > 1.5:
        reco.append("Reject trend is elevated. Inspect causal adoption and lifecycle gates.")
    if z_lineage > 1.5:
        reco.append("lineage_factor moved sharply. Validate tuning step and compare report.")
    if not reco:
        reco.append("No urgent anomaly detected. Continue monitoring.")

    return {
        "timestamp": _iso_now(),
        "risk_level": risk,
        "anomaly_score": round(anomaly_score, 6),
        "fast_flags": fast_flags,
        "signals": {
            "current": {
                "fail_count": cur_fail,
                "lineage_delta": cur_lineage_delta,
                "hyper_delta": cur_hyper_delta,
                "rejected_recent": cur_reject,
            },
            "zscore": {
                "fail": round(z_fail, 6),
                "lineage_delta": round(z_lineage, 6),
                "hyper_delta": round(z_hyper, 6),
                "rejected_recent": round(z_reject, 6),
            },
            "ewma_latest": {
                "fail": round(ew_fail[-1], 6) if ew_fail else 0.0,
                "rejected_recent": round(ew_reject[-1], 6) if ew_reject else 0.0,
                "hyper_delta": round(ew_hyper[-1], 6) if ew_hyper else 0.0,
            },
        },
        "context": {
            "recent_event_count_7d": len(recent),
            "health_status": health_report.get("status", "unknown"),
            "hyper_candidates": _safe_float(hyper_summary.get("count"), 0.0),
        },
        "recommendation": reco,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Detect anomaly from NoStall health and trend signals.")
    parser.add_argument("--health-report", default="no_stall/research/health_report.json")
    parser.add_argument("--health-events", default="no_stall/research/health_events.jsonl")
    parser.add_argument("--lifecycle-data", default="no_stall/research/law_lifecycle_data.json")
    parser.add_argument("--hyper-summary", default="no_stall/research/hyper_summary.json")
    parser.add_argument("--out-json", default="no_stall/research/anomaly_report.json")
    parser.add_argument("--out-events", default="no_stall/research/anomaly_events.jsonl")
    parser.add_argument("--out-heatmap", default="no_stall/research/anomaly_heatmap.json")
    args = parser.parse_args()

    health_report = _read_json(Path(args.health_report))
    health_events = _read_jsonl(Path(args.health_events))
    lifecycle_data = _read_json(Path(args.lifecycle_data))
    hyper_summary = _read_json(Path(args.hyper_summary))

    report = detect_anomaly(health_report, health_events, lifecycle_data, hyper_summary)

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_events = Path(args.out_events)
    out_events.parent.mkdir(parents=True, exist_ok=True)
    with out_events.open("a", encoding="utf-8") as f:
        f.write(json.dumps(report, ensure_ascii=False) + "\n")

    heatmap = {
        "timestamp": report["timestamp"],
        "risk_level": report["risk_level"],
        "anomaly_score": report["anomaly_score"],
        "signals": report["signals"]["zscore"],
    }
    out_heatmap = Path(args.out_heatmap)
    out_heatmap.parent.mkdir(parents=True, exist_ok=True)
    out_heatmap.write_text(json.dumps(heatmap, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"anomaly_json={out_json}")
    print(f"anomaly_events={out_events}")
    print(f"anomaly_heatmap={out_heatmap}")


if __name__ == "__main__":
    main()
