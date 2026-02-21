"""Self-stabilizer for NoStall (14th line).

Reads anomaly/drift signals and applies bounded parameter adjustments.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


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


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _risk_bucket(anomaly_risk: str, drift_risk: str) -> str:
    order = {"green": 0, "yellow": 1, "red": 2}
    a = order.get(str(anomaly_risk).lower(), 0)
    d = order.get(str(drift_risk).lower(), 0)
    m = max(a, d)
    if m >= 2:
        return "high"
    if m >= 1:
        return "mid"
    return "low"


def _compute_deltas(risk_bucket: str) -> Dict[str, float]:
    # bounded deltas only (safe mode)
    if risk_bucket == "high":
        return {
            "lineage_factor": -0.02,
            "mutation_rate": -0.02,
            "selection_pressure": 0.02,
            "population_cap_step": -200.0,
        }
    if risk_bucket == "mid":
        return {
            "lineage_factor": -0.01,
            "mutation_rate": -0.01,
            "selection_pressure": 0.01,
            "population_cap_step": -100.0,
        }
    return {
        "lineage_factor": 0.0,
        "mutation_rate": 0.0,
        "selection_pressure": 0.0,
        "population_cap_step": 0.0,
    }


def stabilize(
    anomaly_report: Dict[str, Any],
    drift_forecast: Dict[str, Any],
    lineage_cfg: Dict[str, Any],
    mutation_cfg: Dict[str, Any],
) -> Dict[str, Any]:
    anomaly_risk = str(anomaly_report.get("risk_level", "green")).lower()
    drift_risk = str(drift_forecast.get("risk_level", "green")).lower()
    risk_bucket = _risk_bucket(anomaly_risk, drift_risk)

    lineage_before = _safe_float(lineage_cfg.get("lineage_factor"), 0.05)
    mutation_before = _safe_float(mutation_cfg.get("mutation_rate"), 0.10)
    selection_before = _safe_float(mutation_cfg.get("selection_pressure"), 0.50)
    pop_before = _safe_float(mutation_cfg.get("population_cap_step"), 500.0)

    delta = _compute_deltas(risk_bucket)

    lineage_after = _clamp(lineage_before + _safe_float(delta.get("lineage_factor"), 0.0), 0.0, 0.2)
    mutation_after = _clamp(mutation_before + _safe_float(delta.get("mutation_rate"), 0.0), 0.0, 1.0)
    selection_after = _clamp(selection_before + _safe_float(delta.get("selection_pressure"), 0.0), 0.0, 1.0)
    pop_after = _clamp(pop_before + _safe_float(delta.get("population_cap_step"), 0.0), 0.0, 100000.0)

    actions = {
        "timestamp": _iso_now(),
        "risk": {
            "anomaly_risk": anomaly_risk,
            "drift_risk": drift_risk,
            "bucket": risk_bucket,
            "anomaly_score": _safe_float(anomaly_report.get("anomaly_score"), 0.0),
            "drift_score": _safe_float(drift_forecast.get("risk_score"), 0.0),
        },
        "before": {
            "lineage_factor": round(lineage_before, 6),
            "mutation_rate": round(mutation_before, 6),
            "selection_pressure": round(selection_before, 6),
            "population_cap_step": round(pop_before, 6),
        },
        "after": {
            "lineage_factor": round(lineage_after, 6),
            "mutation_rate": round(mutation_after, 6),
            "selection_pressure": round(selection_after, 6),
            "population_cap_step": round(pop_after, 6),
        },
        "delta": {
            "lineage_factor": round(lineage_after - lineage_before, 6),
            "mutation_rate": round(mutation_after - mutation_before, 6),
            "selection_pressure": round(selection_after - selection_before, 6),
            "population_cap_step": round(pop_after - pop_before, 6),
        },
        "recommendation": drift_forecast.get("recommendation", []),
    }
    return actions


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NoStall self-stabilizer.")
    parser.add_argument("--anomaly-report", default="no_stall/research/anomaly_report.json")
    parser.add_argument("--drift-forecast", default="no_stall/research/drift_forecast.json")
    parser.add_argument("--lineage-config", default="no_stall/config/driver_lineage_config.json")
    parser.add_argument("--mutation-config", default="no_stall/config/mutation_control.json")
    parser.add_argument("--out-actions", default="no_stall/research/stabilizer_actions.json")
    parser.add_argument("--out-events", default="no_stall/research/stabilizer_events.jsonl")
    args = parser.parse_args()

    anomaly = _read_json(Path(args.anomaly_report))
    drift = _read_json(Path(args.drift_forecast))
    lineage_cfg = _read_json(Path(args.lineage_config))
    mutation_cfg = _read_json(Path(args.mutation_config))

    if not mutation_cfg:
        mutation_cfg = {
            "mutation_rate": 0.10,
            "selection_pressure": 0.50,
            "population_cap_step": 500.0,
            "updated_utc": "",
            "source": "default",
        }

    actions = stabilize(anomaly, drift, lineage_cfg, mutation_cfg)

    # persist configs (bounded update)
    lineage_next = {
        **lineage_cfg,
        "lineage_factor": actions["after"]["lineage_factor"],
        "updated_utc": actions["timestamp"],
        "source": "self_stabilizer",
    }
    mutation_next = {
        **mutation_cfg,
        "mutation_rate": actions["after"]["mutation_rate"],
        "selection_pressure": actions["after"]["selection_pressure"],
        "population_cap_step": actions["after"]["population_cap_step"],
        "updated_utc": actions["timestamp"],
        "source": "self_stabilizer",
    }

    _write_json(Path(args.lineage_config), lineage_next)
    _write_json(Path(args.mutation_config), mutation_next)
    _write_json(Path(args.out_actions), actions)

    out_events = Path(args.out_events)
    out_events.parent.mkdir(parents=True, exist_ok=True)
    with out_events.open("a", encoding="utf-8") as f:
        f.write(json.dumps(actions, ensure_ascii=False) + "\n")

    print(f"stabilizer_actions={args.out_actions}")
    print(f"stabilizer_events={args.out_events}")
    print(f"lineage_factor={actions['after']['lineage_factor']:.6f}")


if __name__ == "__main__":
    main()
