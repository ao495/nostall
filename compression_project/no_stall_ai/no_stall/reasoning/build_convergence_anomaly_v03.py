from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_HISTORY_JSONL = Path("no_stall/reasoning/output/convergence_trace_history_v01.jsonl")
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_anomaly_v03.json")


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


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


def evaluate_convergence_anomaly_v03(
    rows: List[Dict[str, Any]],
    *,
    window_days: int = 7,
    stability_warning_threshold: float = 0.65,
    stability_critical_threshold: float = 0.55,
    final_quality_warning_threshold: float = 0.55,
    component_warning_threshold: float = 0.45,
) -> Dict[str, Any]:
    recent = [r for r in rows if isinstance(r, dict)][-max(1, int(window_days)) :]
    stability_values = [_to_float(r.get("stability_score", 0.0), 0.0) for r in recent]
    final_quality_values = [_to_float(r.get("final_quality_score", 0.0), 0.0) for r in recent]

    latest_stability = stability_values[-1] if stability_values else 0.0
    latest_final_quality = final_quality_values[-1] if final_quality_values else 0.0
    avg_stability = (sum(stability_values) / len(stability_values)) if stability_values else 0.0

    instant_drop = (
        latest_stability < stability_warning_threshold
        or latest_final_quality < final_quality_warning_threshold
    )
    critical_drop = latest_stability < stability_critical_threshold

    downward_trend = False
    if len(stability_values) >= 3:
        a, b, c = stability_values[-3], stability_values[-2], stability_values[-1]
        downward_trend = (a > b) and (b > c)

    latest_row = recent[-1] if recent else {}
    variance_score = _to_float(latest_row.get("variance_score", 1.0), 1.0)
    monotonicity_score = _to_float(latest_row.get("monotonicity_score", 1.0), 1.0)
    contradiction_score = _to_float(latest_row.get("contradiction_score", 1.0), 1.0)
    component_anomaly = {
        "variance": variance_score < component_warning_threshold,
        "monotonicity": monotonicity_score < component_warning_threshold,
        "contradiction": contradiction_score < component_warning_threshold,
    }
    component_any = any(component_anomaly.values())

    reasons: List[str] = []
    if critical_drop:
        reasons.append("critical_stability_drop")
    if instant_drop and not critical_drop:
        reasons.append("instant_drop")
    if downward_trend:
        reasons.append("downward_trend")
    if component_anomaly["variance"]:
        reasons.append("component_variance")
    if component_anomaly["monotonicity"]:
        reasons.append("component_monotonicity")
    if component_anomaly["contradiction"]:
        reasons.append("component_contradiction")

    if critical_drop or (downward_trend and latest_stability < stability_warning_threshold):
        status = "Critical"
    elif instant_drop or downward_trend or component_any:
        status = "Warning"
    else:
        status = "OK"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v0.3",
        "window_days": int(window_days),
        "sample_count": len(recent),
        "latest_stability": latest_stability,
        "avg_stability": avg_stability,
        "latest_final_quality": latest_final_quality,
        "instant_drop": instant_drop,
        "downward_trend": downward_trend,
        "component_anomaly": component_anomaly,
        "status": status,
        "reasons": reasons,
        "stability_values": stability_values,
    }


def build_convergence_anomaly_v03(*, history_jsonl: Path, output_json: Path, window_days: int = 7) -> Path:
    rows = _read_jsonl(history_jsonl)
    payload = evaluate_convergence_anomaly_v03(rows, window_days=window_days)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Build convergence anomaly (v0.3) from convergence history.")
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_JSONL))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    p.add_argument("--window-days", type=int, default=7)
    args = p.parse_args()

    out = build_convergence_anomaly_v03(
        history_jsonl=Path(args.history_jsonl),
        output_json=Path(args.output_json),
        window_days=max(1, int(args.window_days)),
    )
    print(f"convergence_anomaly_json={out}")


if __name__ == "__main__":
    main()

