from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_HISTORY_JSONL = Path("no_stall/reasoning/output/convergence_trace_history_v01.jsonl")
DEFAULT_ANOMALY_JSON = Path("no_stall/reasoning/output/convergence_anomaly_v03.json")
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_v04.json")
DEFAULT_OUTPUT_HISTORY_JSONL = Path("no_stall/reasoning/output/convergence_drift_history_v04.jsonl")


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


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


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _slope(vals: List[float]) -> float:
    if len(vals) < 2:
        return 0.0
    return (vals[-1] - vals[0]) / float(len(vals) - 1)


def _append_history_row(path: Path, payload: Dict[str, Any]) -> None:
    row = {
        "timestamp": payload.get("timestamp"),
        "version": payload.get("version", "v0.4"),
        "likelihood": _to_float(payload.get("likelihood", 0.0), 0.0),
        "level": str(payload.get("level", "Low")),
        "drivers": payload.get("drivers", []) if isinstance(payload.get("drivers"), list) else [],
        "slopes": payload.get("slopes", {}) if isinstance(payload.get("slopes"), dict) else {},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def evaluate_convergence_drift_forecast_v04(
    rows: List[Dict[str, Any]],
    anomaly: Dict[str, Any],
    *,
    window_days: int = 7,
) -> Dict[str, Any]:
    recent = [r for r in rows if isinstance(r, dict)][-max(2, int(window_days)) :]
    if not recent:
        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "v0.4",
            "window_days": int(window_days),
            "sample_count": 0,
            "likelihood": 0.0,
            "level": "Low",
            "drivers": [],
            "components": {},
            "slopes": {},
        }

    s_vals = [_to_float(r.get("stability_score", 0.0), 0.0) for r in recent]
    v_vals = [_to_float(r.get("variance_score", 0.0), 0.0) for r in recent]
    m_vals = [_to_float(r.get("monotonicity_score", 0.0), 0.0) for r in recent]
    c_vals = [_to_float(r.get("contradiction_score", 0.0), 0.0) for r in recent]
    q_vals = [_to_float(r.get("final_quality_score", 0.0), 0.0) for r in recent]
    step_vals = [_to_float(r.get("steps_score", 0.0), 0.0) for r in recent]

    slopes = {
        "stability": _slope(s_vals),
        "variance": _slope(v_vals),
        "monotonicity": _slope(m_vals),
        "contradiction": _slope(c_vals),
        "final_quality": _slope(q_vals),
        "steps": _slope(step_vals),
    }

    # scoreの下降をリスクとして扱う
    c_stability = _clamp01((-slopes["stability"]) / 0.05) * 0.35
    c_variance = _clamp01((-slopes["variance"]) / 0.05) * 0.18
    c_monotonicity = _clamp01((-slopes["monotonicity"]) / 0.05) * 0.17
    c_contradiction = _clamp01((-slopes["contradiction"]) / 0.05) * 0.12
    c_final_quality = _clamp01((-slopes["final_quality"]) / 0.05) * 0.12
    c_steps = _clamp01((-slopes["steps"]) / 0.05) * 0.06

    components = {
        "stability_drop": c_stability,
        "variance_drop": c_variance,
        "monotonicity_drop": c_monotonicity,
        "contradiction_drop": c_contradiction,
        "final_quality_drop": c_final_quality,
        "steps_drop": c_steps,
    }

    anomaly_boost = 0.0
    status = str(anomaly.get("status", "OK"))
    if status == "Critical":
        anomaly_boost += 0.25
    elif status == "Warning":
        anomaly_boost += 0.12
    if bool(anomaly.get("instant_drop", False)):
        anomaly_boost += 0.10
    if bool(anomaly.get("downward_trend", False)):
        anomaly_boost += 0.08
    comp_an = anomaly.get("component_anomaly", {})
    if isinstance(comp_an, dict):
        if bool(comp_an.get("variance", False)):
            anomaly_boost += 0.05
        if bool(comp_an.get("monotonicity", False)):
            anomaly_boost += 0.05
        if bool(comp_an.get("contradiction", False)):
            anomaly_boost += 0.05

    likelihood = _clamp01(sum(components.values()) + anomaly_boost)
    if likelihood >= 0.75:
        level = "High"
    elif likelihood >= 0.45:
        level = "Medium"
    else:
        level = "Low"

    driver_pairs = sorted(components.items(), key=lambda kv: kv[1], reverse=True)
    drivers = [k for k, v in driver_pairs if v >= 0.05][:3]
    if anomaly_boost >= 0.12:
        drivers.append("anomaly_boost")

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v0.4",
        "window_days": int(window_days),
        "sample_count": len(recent),
        "likelihood": likelihood,
        "level": level,
        "drivers": drivers,
        "components": components,
        "slopes": slopes,
        "anomaly_boost": anomaly_boost,
        "anomaly_status": status,
    }


def build_convergence_drift_forecast_v04(
    *,
    history_jsonl: Path,
    anomaly_json: Path,
    output_json: Path,
    output_history_jsonl: Path | None = None,
    window_days: int = 7,
) -> Path:
    rows = _read_jsonl(history_jsonl)
    anomaly = _read_json(anomaly_json)
    payload = evaluate_convergence_drift_forecast_v04(rows, anomaly, window_days=window_days)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if output_history_jsonl is not None:
        _append_history_row(output_history_jsonl, payload)
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Build convergence drift forecast (v0.4).")
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_JSONL))
    p.add_argument("--anomaly-json", default=str(DEFAULT_ANOMALY_JSON))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    p.add_argument("--output-history-jsonl", default=str(DEFAULT_OUTPUT_HISTORY_JSONL))
    p.add_argument("--window-days", type=int, default=7)
    args = p.parse_args()

    out = build_convergence_drift_forecast_v04(
        history_jsonl=Path(args.history_jsonl),
        anomaly_json=Path(args.anomaly_json),
        output_json=Path(args.output_json),
        output_history_jsonl=Path(args.output_history_jsonl),
        window_days=max(2, int(args.window_days)),
    )
    print(f"convergence_drift_forecast_json={out}")
    print(f"convergence_drift_history_jsonl={Path(args.output_history_jsonl)}")


if __name__ == "__main__":
    main()
