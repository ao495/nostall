from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


DEFAULT_BEFORE_FORECAST_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_before_v061.json")
DEFAULT_BEFORE_ANOMALY_JSON = Path("no_stall/reasoning/output/convergence_anomaly_before_v061.json")
DEFAULT_AFTER_FORECAST_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_v04.json")
DEFAULT_AFTER_ANOMALY_JSON = Path("no_stall/reasoning/output/convergence_anomaly_v03.json")
DEFAULT_APPLIED_JSON = Path("no_stall/reasoning/output/convergence_self_heal_applied_v061.json")
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_self_heal_outcome_v062.json")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _level_score(level: str) -> int:
    s = str(level or "Low")
    if s == "High":
        return 3
    if s == "Medium":
        return 2
    return 1


def evaluate_self_heal_outcome_v062(
    *,
    before_forecast: Dict[str, Any],
    before_anomaly: Dict[str, Any],
    after_forecast: Dict[str, Any],
    after_anomaly: Dict[str, Any],
    applied: Dict[str, Any],
) -> Dict[str, Any]:
    before_like = _to_float(before_forecast.get("likelihood", 0.0), 0.0)
    after_like = _to_float(after_forecast.get("likelihood", 0.0), 0.0)
    like_delta = after_like - before_like

    before_level = str(before_forecast.get("level", "Low"))
    after_level = str(after_forecast.get("level", "Low"))
    level_delta = _level_score(after_level) - _level_score(before_level)

    before_anom = str(before_anomaly.get("status", "OK"))
    after_anom = str(after_anomaly.get("status", "OK"))
    anom_delta = _level_score(before_anom.replace("Warning", "Medium").replace("Critical", "High")) - _level_score(
        after_anom.replace("Warning", "Medium").replace("Critical", "High")
    )

    act = applied.get("applied", {}) if isinstance(applied.get("applied"), dict) else {}
    triggered = bool(applied.get("triggered", False))
    rerun = bool(act.get("rerun_converge_v01", False))
    reset = bool(act.get("reset_filter_weights", False))
    boost = int(act.get("heal_depth_boost", 0) or 0)

    # 判定は保守的に、drift likelihood と level 改善を主に使う
    if not triggered:
        outcome = "not_triggered"
    elif (like_delta <= -0.08) or (level_delta <= -1):
        outcome = "success"
    elif (like_delta < 0.0) or (level_delta < 0) or (anom_delta > 0):
        outcome = "partial"
    else:
        outcome = "failure"

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v0.6.2",
        "triggered": triggered,
        "outcome": outcome,
        "before": {
            "likelihood": before_like,
            "level": before_level,
            "anomaly_status": before_anom,
        },
        "after": {
            "likelihood": after_like,
            "level": after_level,
            "anomaly_status": after_anom,
        },
        "delta": {
            "likelihood": like_delta,
            "level_score": level_delta,
            "anomaly_score": anom_delta,
        },
        "applied": {
            "rerun_converge_v01": rerun,
            "reset_filter_weights": reset,
            "heal_depth_boost": boost,
        },
    }


def build_self_heal_outcome_v062(
    *,
    before_forecast_json: Path,
    before_anomaly_json: Path,
    after_forecast_json: Path,
    after_anomaly_json: Path,
    applied_json: Path,
    output_json: Path,
) -> Path:
    payload = evaluate_self_heal_outcome_v062(
        before_forecast=_read_json(before_forecast_json),
        before_anomaly=_read_json(before_anomaly_json),
        after_forecast=_read_json(after_forecast_json),
        after_anomaly=_read_json(after_anomaly_json),
        applied=_read_json(applied_json),
    )
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Build convergence self-heal outcome (v0.6.2).")
    p.add_argument("--before-forecast-json", default=str(DEFAULT_BEFORE_FORECAST_JSON))
    p.add_argument("--before-anomaly-json", default=str(DEFAULT_BEFORE_ANOMALY_JSON))
    p.add_argument("--after-forecast-json", default=str(DEFAULT_AFTER_FORECAST_JSON))
    p.add_argument("--after-anomaly-json", default=str(DEFAULT_AFTER_ANOMALY_JSON))
    p.add_argument("--applied-json", default=str(DEFAULT_APPLIED_JSON))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    args = p.parse_args()

    out = build_self_heal_outcome_v062(
        before_forecast_json=Path(args.before_forecast_json),
        before_anomaly_json=Path(args.before_anomaly_json),
        after_forecast_json=Path(args.after_forecast_json),
        after_anomaly_json=Path(args.after_anomaly_json),
        applied_json=Path(args.applied_json),
        output_json=Path(args.output_json),
    )
    print(f"convergence_self_heal_outcome_json={out}")


if __name__ == "__main__":
    main()

