from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, List


DEFAULT_SCHEDULER_HISTORY_PATH = Path("no_stall/scheduler/scheduler_history.jsonl")
DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH = Path("no_stall/research/net_mini_outputs/parallel_outputs_history_v05.jsonl")
DEFAULT_OUTPUT_ALERTS_JSON = Path("no_stall/scheduler/scheduler_alerts.json")
DEFAULT_OUTPUT_ALERTS_HISTORY_JSONL = Path("no_stall/scheduler/scheduler_alerts.jsonl")
DEFAULT_OUTPUT_VALIDATOR_REPORT_JSON = Path("no_stall/scheduler/history_validator_report.json")
DEFAULT_OUTPUT_PRECISION_SUMMARY_JSON = Path("no_stall/scheduler/alert_precision_summary.json")


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    except OSError:
        return []
    return rows


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, ensure_ascii=False) for r in rows]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _parse_date(text: Any) -> date | None:
    s = str(text or "").strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s).date()
    except ValueError:
        return None


def _build_history_validator_report(history_rows: List[Dict[str, Any]], window_days: int = 30) -> Dict[str, Any]:
    dates = sorted({_parse_date(r.get("date")) for r in history_rows if isinstance(r, dict)})
    dates = [d for d in dates if d is not None]
    if not dates:
        return {
            "status": "missing_history",
            "window_days": int(window_days),
            "latest_date": "",
            "missing_count": 0,
            "missing_dates": [],
            "observed_count": 0,
        }

    latest = dates[-1]
    start = latest - timedelta(days=max(0, int(window_days) - 1))
    observed = {d for d in dates if start <= d <= latest}
    expected = [start + timedelta(days=i) for i in range((latest - start).days + 1)]
    missing = [d.isoformat() for d in expected if d not in observed]
    return {
        "status": "ok" if not missing else "missing_history",
        "window_days": int(window_days),
        "latest_date": latest.isoformat(),
        "missing_count": len(missing),
        "missing_dates": missing,
        "observed_count": len(observed),
    }


def _detect_merge_spike(values: List[float], ratio_threshold: float = 0.5) -> Dict[str, Any]:
    if len(values) < 2:
        latest = values[-1] if values else 0.0
        return {"triggered": False, "latest": latest, "baseline": latest, "delta_ratio": 0.0}
    latest = values[-1]
    baseline_values = values[:-1]
    baseline = mean(baseline_values) if baseline_values else 0.0
    if baseline <= 0:
        delta_ratio = 0.0 if latest <= 0 else 1.0
    else:
        delta_ratio = (latest - baseline) / baseline
    return {
        "triggered": bool(delta_ratio > ratio_threshold),
        "latest": latest,
        "baseline": baseline,
        "delta_ratio": delta_ratio,
    }


def _detect_std_spike(values: List[float], sigma_threshold: float = 2.0) -> Dict[str, Any]:
    if len(values) < 3:
        latest = values[-1] if values else 0.0
        return {"triggered": False, "latest": latest, "baseline_mean": latest, "zscore": 0.0}
    latest = values[-1]
    baseline_values = values[:-1]
    mu = mean(baseline_values)
    sigma = pstdev(baseline_values)
    if sigma <= 1e-12:
        zscore = 0.0 if latest <= mu else 99.0
    else:
        zscore = (latest - mu) / sigma
    return {
        "triggered": bool(zscore > sigma_threshold),
        "latest": latest,
        "baseline_mean": mu,
        "zscore": zscore,
    }


def _compute_precision_summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    judged = [r for r in rows if isinstance(r, dict) and isinstance(r.get("false_positive"), bool)]
    if not judged:
        return {"evaluated_alerts": 0, "false_positive_count": 0, "false_positive_rate": 0.0}
    fp = sum(1 for r in judged if bool(r.get("false_positive")))
    total = len(judged)
    return {
        "evaluated_alerts": total,
        "false_positive_count": fp,
        "false_positive_rate": (float(fp) / float(total)) if total > 0 else 0.0,
    }


def build_observation_alerts(
    *,
    scheduler_history_jsonl: Path | None = None,
    parallel_outputs_history_jsonl: Path | None = None,
    output_alerts_json: Path | None = None,
    output_alerts_history_jsonl: Path | None = None,
    output_validator_report_json: Path | None = None,
    output_precision_summary_json: Path | None = None,
    window_days: int = 30,
    merge_spike_ratio_threshold: float = 0.5,
    std_spike_sigma_threshold: float = 2.0,
) -> Dict[str, Any]:
    history_rows = _read_jsonl(scheduler_history_jsonl or DEFAULT_SCHEDULER_HISTORY_PATH)
    parallel_rows = _read_jsonl(parallel_outputs_history_jsonl or DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH)
    alerts_history_path = output_alerts_history_jsonl or DEFAULT_OUTPUT_ALERTS_HISTORY_JSONL
    alerts_history = _read_jsonl(alerts_history_path)

    validator = _build_history_validator_report(history_rows, window_days=window_days)

    recent_parallel = [r for r in parallel_rows if isinstance(r, dict)][-max(2, int(window_days)) :]
    merge_values = [_to_float(r.get("integration_merges", 0), 0.0) for r in recent_parallel]
    std_values = [_to_float(r.get("centroid_distance_std_avg", 0.0), 0.0) for r in recent_parallel]

    merge_spike = _detect_merge_spike(merge_values, ratio_threshold=merge_spike_ratio_threshold)
    std_spike = _detect_std_spike(std_values, sigma_threshold=std_spike_sigma_threshold)
    missing_history = bool(validator.get("missing_count", 0) > 0)

    now = datetime.now(timezone.utc)
    alert_payload = {
        "version": "v1.0.1",
        "timestamp": now.isoformat(),
        "date": now.date().isoformat(),
        "window_days": int(window_days),
        "merge_spike": bool(merge_spike["triggered"]),
        "std_spike": bool(std_spike["triggered"]),
        "missing_history": missing_history,
        "metrics": {
            "merge_latest": _to_float(merge_spike["latest"], 0.0),
            "merge_baseline": _to_float(merge_spike["baseline"], 0.0),
            "merge_delta_ratio": _to_float(merge_spike["delta_ratio"], 0.0),
            "std_latest": _to_float(std_spike["latest"], 0.0),
            "std_baseline_mean": _to_float(std_spike["baseline_mean"], 0.0),
            "std_zscore": _to_float(std_spike["zscore"], 0.0),
            "history_missing_count": int(validator.get("missing_count", 0)),
        },
    }
    alert_payload["alert_triggered"] = bool(
        alert_payload["merge_spike"] or alert_payload["std_spike"] or alert_payload["missing_history"]
    )

    if alerts_history:
        prev = alerts_history[-1]
        prev_fp = prev.get("false_positive") if isinstance(prev, dict) else None
        if isinstance(prev, dict) and prev.get("alert_triggered") and prev_fp is None:
            prev["false_positive"] = not bool(alert_payload["alert_triggered"])
            prev["evaluated_at"] = alert_payload["timestamp"]

    alert_row = dict(alert_payload)
    alert_row["false_positive"] = None
    alerts_history.append(alert_row)

    precision_summary = _compute_precision_summary(alerts_history)
    precision_summary["timestamp"] = now.isoformat()

    _write_json(output_alerts_json or DEFAULT_OUTPUT_ALERTS_JSON, alert_payload)
    _write_jsonl(alerts_history_path, alerts_history)
    _write_json(output_validator_report_json or DEFAULT_OUTPUT_VALIDATOR_REPORT_JSON, validator)
    _write_json(output_precision_summary_json or DEFAULT_OUTPUT_PRECISION_SUMMARY_JSON, precision_summary)

    return {
        "alerts": alert_payload,
        "validator": validator,
        "precision": precision_summary,
        "history_rows": len(alerts_history),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Build Gen1 observation alerts and precision summary.")
    p.add_argument("--scheduler-history-jsonl", default=str(DEFAULT_SCHEDULER_HISTORY_PATH))
    p.add_argument("--parallel-outputs-history-jsonl", default=str(DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH))
    p.add_argument("--output-alerts-json", default=str(DEFAULT_OUTPUT_ALERTS_JSON))
    p.add_argument("--output-alerts-history-jsonl", default=str(DEFAULT_OUTPUT_ALERTS_HISTORY_JSONL))
    p.add_argument("--output-validator-report-json", default=str(DEFAULT_OUTPUT_VALIDATOR_REPORT_JSON))
    p.add_argument("--output-precision-summary-json", default=str(DEFAULT_OUTPUT_PRECISION_SUMMARY_JSON))
    p.add_argument("--window-days", type=int, default=30)
    p.add_argument("--merge-spike-ratio-threshold", type=float, default=0.5)
    p.add_argument("--std-spike-sigma-threshold", type=float, default=2.0)
    args = p.parse_args()

    result = build_observation_alerts(
        scheduler_history_jsonl=Path(args.scheduler_history_jsonl),
        parallel_outputs_history_jsonl=Path(args.parallel_outputs_history_jsonl),
        output_alerts_json=Path(args.output_alerts_json),
        output_alerts_history_jsonl=Path(args.output_alerts_history_jsonl),
        output_validator_report_json=Path(args.output_validator_report_json),
        output_precision_summary_json=Path(args.output_precision_summary_json),
        window_days=int(args.window_days),
        merge_spike_ratio_threshold=float(args.merge_spike_ratio_threshold),
        std_spike_sigma_threshold=float(args.std_spike_sigma_threshold),
    )
    print(f"scheduler_alerts={result['alerts'].get('alert_triggered', False)}")
    print(f"scheduler_missing_history={result['validator'].get('missing_count', 0)}")
    print(f"scheduler_false_positive_rate={_to_float(result['precision'].get('false_positive_rate', 0.0), 0.0):.4f}")


if __name__ == "__main__":
    main()
