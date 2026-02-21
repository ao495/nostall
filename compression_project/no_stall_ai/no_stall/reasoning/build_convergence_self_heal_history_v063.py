from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_OUTCOME_JSON = Path("no_stall/reasoning/output/convergence_self_heal_outcome_v062.json")
DEFAULT_SELF_HEAL_JSON = Path("no_stall/reasoning/output/convergence_self_heal_v06.json")
DEFAULT_APPLIED_JSON = Path("no_stall/reasoning/output/convergence_self_heal_applied_v061.json")
DEFAULT_BEFORE_FORECAST_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_before_v061.json")
DEFAULT_BEFORE_ANOMALY_JSON = Path("no_stall/reasoning/output/convergence_anomaly_before_v061.json")
DEFAULT_AFTER_FORECAST_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_v04.json")
DEFAULT_AFTER_ANOMALY_JSON = Path("no_stall/reasoning/output/convergence_anomaly_v03.json")
DEFAULT_OUTPUT_HISTORY_JSONL = Path("no_stall/reasoning/output/heal_outcome_history_v063.jsonl")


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


def _to_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _to_list(v: Any) -> List[str]:
    if not isinstance(v, list):
        return []
    return [str(x) for x in v]


def append_self_heal_outcome_history_v063(
    *,
    outcome_json: Path,
    self_heal_json: Path,
    applied_json: Path,
    before_forecast_json: Path,
    before_anomaly_json: Path,
    after_forecast_json: Path,
    after_anomaly_json: Path,
    output_history_jsonl: Path,
) -> Dict[str, Any]:
    outcome = _read_json(outcome_json)
    self_heal = _read_json(self_heal_json)
    applied = _read_json(applied_json)
    before_forecast = _read_json(before_forecast_json)
    before_anomaly = _read_json(before_anomaly_json)
    after_forecast = _read_json(after_forecast_json)
    after_anomaly = _read_json(after_anomaly_json)

    applied_obj = applied.get("applied", {}) if isinstance(applied.get("applied"), dict) else {}
    before_drivers = _to_list(before_forecast.get("drivers", []))
    after_drivers = _to_list(after_forecast.get("drivers", []))

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v0.6.3",
        "severity": str(self_heal.get("severity", "none")),
        "action": {
            "rerun": bool(applied_obj.get("rerun_converge_v01", False)),
            "reset": bool(applied_obj.get("reset_filter_weights", False)),
            "depth_boost": _to_int(applied_obj.get("heal_depth_boost", 0), 0),
            "max_retries": _to_int(applied_obj.get("max_retries_per_task", 1), 1),
        },
        "before": {
            "likelihood": _to_float(before_forecast.get("likelihood", 0.0), 0.0),
            "anomaly_level": str(before_anomaly.get("status", "OK")),
            "level": str(before_forecast.get("level", "Low")),
            "drivers": before_drivers,
        },
        "after": {
            "likelihood": _to_float(after_forecast.get("likelihood", 0.0), 0.0),
            "anomaly_level": str(after_anomaly.get("status", "OK")),
            "level": str(after_forecast.get("level", "Low")),
            "drivers": after_drivers,
        },
        "delta": {
            "likelihood_diff": _to_float(outcome.get("delta", {}).get("likelihood", 0.0), 0.0),
            "anomaly_diff": _to_int(outcome.get("delta", {}).get("anomaly_score", 0), 0),
            "level_diff": _to_int(outcome.get("delta", {}).get("level_score", 0), 0),
            "driver_changes": {
                "added": [d for d in after_drivers if d not in before_drivers],
                "removed": [d for d in before_drivers if d not in after_drivers],
            },
        },
        "effectiveness": str(outcome.get("outcome", "not_triggered")),
    }

    output_history_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with output_history_jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def main() -> None:
    p = argparse.ArgumentParser(description="Append self-heal outcome history (v0.6.3).")
    p.add_argument("--outcome-json", default=str(DEFAULT_OUTCOME_JSON))
    p.add_argument("--self-heal-json", default=str(DEFAULT_SELF_HEAL_JSON))
    p.add_argument("--applied-json", default=str(DEFAULT_APPLIED_JSON))
    p.add_argument("--before-forecast-json", default=str(DEFAULT_BEFORE_FORECAST_JSON))
    p.add_argument("--before-anomaly-json", default=str(DEFAULT_BEFORE_ANOMALY_JSON))
    p.add_argument("--after-forecast-json", default=str(DEFAULT_AFTER_FORECAST_JSON))
    p.add_argument("--after-anomaly-json", default=str(DEFAULT_AFTER_ANOMALY_JSON))
    p.add_argument("--output-history-jsonl", default=str(DEFAULT_OUTPUT_HISTORY_JSONL))
    args = p.parse_args()

    row = append_self_heal_outcome_history_v063(
        outcome_json=Path(args.outcome_json),
        self_heal_json=Path(args.self_heal_json),
        applied_json=Path(args.applied_json),
        before_forecast_json=Path(args.before_forecast_json),
        before_anomaly_json=Path(args.before_anomaly_json),
        after_forecast_json=Path(args.after_forecast_json),
        after_anomaly_json=Path(args.after_anomaly_json),
        output_history_jsonl=Path(args.output_history_jsonl),
    )
    print(f"self_heal_history_jsonl={Path(args.output_history_jsonl)}")
    print(f"self_heal_history_effectiveness={row.get('effectiveness', 'unknown')}")


if __name__ == "__main__":
    main()

