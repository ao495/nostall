from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, List


DEFAULT_SCHEDULER_ALERTS_PATH = Path("no_stall/scheduler/scheduler_alerts.json")
DEFAULT_SCHEDULER_ALERTS_HISTORY_PATH = Path("no_stall/scheduler/scheduler_alerts.jsonl")
DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH = Path("no_stall/research/net_mini_outputs/parallel_outputs_history_v05.jsonl")
DEFAULT_OUTPUT_THRESHOLDS_PATH = Path("no_stall/scheduler/auto_thresholds_v201.json")
DEFAULT_OUTPUT_REPORT_PATH = Path("no_stall/scheduler/auto_threshold_tuning_report_v201.json")

DEFAULT_MERGE_THRESHOLD = 0.50
DEFAULT_STD_THRESHOLD = 2.00
DEFAULT_WINDOW_DAYS = 7
DEFAULT_ALLOW_MISSING_LIMIT = 2


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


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


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _to_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _percentile(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    xs = sorted(values)
    if len(xs) == 1:
        return xs[0]
    qv = min(1.0, max(0.0, q))
    idx = int(round((len(xs) - 1) * qv))
    return xs[idx]


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _compute_merge_ratios(parallel_rows: List[Dict[str, Any]], baseline_window: int = 3) -> List[float]:
    merges = [_to_float(r.get("integration_merges", 0.0), 0.0) for r in parallel_rows if isinstance(r, dict)]
    out: List[float] = []
    for i in range(baseline_window, len(merges)):
        prev = merges[i - baseline_window : i]
        base = mean(prev) if prev else 0.0
        cur = merges[i]
        if base <= 1e-12:
            ratio = 1.0 if cur > 0 else 0.0
        else:
            ratio = (cur - base) / base
        out.append(ratio)
    return out


def _compute_std_zscores(parallel_rows: List[Dict[str, Any]], baseline_window: int = 3) -> List[float]:
    stds = [_to_float(r.get("centroid_distance_std_avg", 0.0), 0.0) for r in parallel_rows if isinstance(r, dict)]
    out: List[float] = []
    for i in range(baseline_window, len(stds)):
        prev = stds[i - baseline_window : i]
        mu = mean(prev) if prev else 0.0
        sigma = pstdev(prev) if len(prev) >= 2 else 0.0
        cur = stds[i]
        if sigma <= 1e-12:
            z = 0.0 if cur <= mu else 3.0
        else:
            z = (cur - mu) / sigma
        out.append(z)
    return out


def build_auto_threshold_tuner_v201(
    *,
    scheduler_alerts_json: Path | None = None,
    scheduler_alerts_history_jsonl: Path | None = None,
    parallel_outputs_history_jsonl: Path | None = None,
    output_thresholds_json: Path | None = None,
    output_report_json: Path | None = None,
    allow_missing_limit: int = DEFAULT_ALLOW_MISSING_LIMIT,
) -> Dict[str, Any]:
    alerts = _read_json(scheduler_alerts_json or DEFAULT_SCHEDULER_ALERTS_PATH)
    alerts_history = _read_jsonl(scheduler_alerts_history_jsonl or DEFAULT_SCHEDULER_ALERTS_HISTORY_PATH)
    parallel_history = _read_jsonl(parallel_outputs_history_jsonl or DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH)

    now = datetime.now(timezone.utc).isoformat()
    window_days = _to_int(alerts.get("window_days", DEFAULT_WINDOW_DAYS), DEFAULT_WINDOW_DAYS)
    metrics = alerts.get("metrics", {}) if isinstance(alerts.get("metrics"), dict) else {}
    missing_count = _to_int(metrics.get("history_missing_count", 0), 0)

    thresholds = {
        "version": "v2.0.1",
        "timestamp": now,
        "window_days": window_days,
        "merge_spike_ratio_threshold": DEFAULT_MERGE_THRESHOLD,
        "std_spike_sigma_threshold": DEFAULT_STD_THRESHOLD,
        "skip_tuning": True,
        "tuned": False,
        "reason": "insufficient_history",
    }

    report: Dict[str, Any] = {
        "version": "v2.0.1",
        "timestamp": now,
        "allow_missing_limit": int(allow_missing_limit),
        "history_missing_count": missing_count,
        "alerts_history_rows": len(alerts_history),
        "parallel_history_rows": len(parallel_history),
        "window_days": window_days,
        "status": "skipped",
        "reason": "insufficient_history",
        "metrics": {},
    }

    if missing_count > int(allow_missing_limit):
        _write_json(output_thresholds_json or DEFAULT_OUTPUT_THRESHOLDS_PATH, thresholds)
        _write_json(output_report_json or DEFAULT_OUTPUT_REPORT_PATH, report)
        return {"thresholds": thresholds, "report": report}

    recent = [r for r in parallel_history if isinstance(r, dict)][-max(7, min(30, window_days * 2)) :]
    merge_ratios = _compute_merge_ratios(recent, baseline_window=3)
    std_zscores = _compute_std_zscores(recent, baseline_window=3)

    if len(merge_ratios) >= 3 and len(std_zscores) >= 3:
        tuned_merge = _clamp(_percentile(merge_ratios, 0.80) + 0.05, 0.20, 2.00)
        tuned_std = _clamp(_percentile(std_zscores, 0.80) + 0.10, 1.00, 4.00)
        thresholds["merge_spike_ratio_threshold"] = round(tuned_merge, 4)
        thresholds["std_spike_sigma_threshold"] = round(tuned_std, 4)
        thresholds["skip_tuning"] = False
        thresholds["tuned"] = True
        thresholds["reason"] = "tuned_from_recent_history"

        report["status"] = "tuned"
        report["reason"] = "tuned_from_recent_history"
        report["metrics"] = {
            "merge_ratio_mean": round(mean(merge_ratios), 6),
            "merge_ratio_p80": round(_percentile(merge_ratios, 0.80), 6),
            "std_zscore_mean": round(mean(std_zscores), 6),
            "std_zscore_p80": round(_percentile(std_zscores, 0.80), 6),
            "merge_ratio_samples": len(merge_ratios),
            "std_zscore_samples": len(std_zscores),
        }
    else:
        report["status"] = "skipped"
        report["reason"] = "insufficient_parallel_samples"
        report["metrics"] = {
            "merge_ratio_samples": len(merge_ratios),
            "std_zscore_samples": len(std_zscores),
        }

    _write_json(output_thresholds_json or DEFAULT_OUTPUT_THRESHOLDS_PATH, thresholds)
    _write_json(output_report_json or DEFAULT_OUTPUT_REPORT_PATH, report)
    return {"thresholds": thresholds, "report": report}


def main() -> None:
    p = argparse.ArgumentParser(description="Build auto-threshold tuner v201 (Gen2 skeleton).")
    p.add_argument("--scheduler-alerts-json", default=str(DEFAULT_SCHEDULER_ALERTS_PATH))
    p.add_argument("--scheduler-alerts-history-jsonl", default=str(DEFAULT_SCHEDULER_ALERTS_HISTORY_PATH))
    p.add_argument("--parallel-outputs-history-jsonl", default=str(DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH))
    p.add_argument("--output-thresholds-json", default=str(DEFAULT_OUTPUT_THRESHOLDS_PATH))
    p.add_argument("--output-report-json", default=str(DEFAULT_OUTPUT_REPORT_PATH))
    p.add_argument("--allow-missing-limit", type=int, default=DEFAULT_ALLOW_MISSING_LIMIT)
    args = p.parse_args()

    result = build_auto_threshold_tuner_v201(
        scheduler_alerts_json=Path(args.scheduler_alerts_json),
        scheduler_alerts_history_jsonl=Path(args.scheduler_alerts_history_jsonl),
        parallel_outputs_history_jsonl=Path(args.parallel_outputs_history_jsonl),
        output_thresholds_json=Path(args.output_thresholds_json),
        output_report_json=Path(args.output_report_json),
        allow_missing_limit=int(args.allow_missing_limit),
    )
    t = result["thresholds"]
    print(f"auto_threshold_skip={str(bool(t.get('skip_tuning', True))).lower()}")
    print(f"auto_threshold_merge={_to_float(t.get('merge_spike_ratio_threshold', DEFAULT_MERGE_THRESHOLD), DEFAULT_MERGE_THRESHOLD):.4f}")
    print(f"auto_threshold_std={_to_float(t.get('std_spike_sigma_threshold', DEFAULT_STD_THRESHOLD), DEFAULT_STD_THRESHOLD):.4f}")


if __name__ == "__main__":
    main()

