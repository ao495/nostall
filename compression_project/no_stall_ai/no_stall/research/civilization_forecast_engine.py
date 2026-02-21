"""Civilization Forecast engine (28th line)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def _phase(ci: float) -> str:
    if ci < 0.20:
        return "Recovery"
    if ci < 0.40:
        return "Stabilize"
    if ci < 0.60:
        return "Growth"
    if ci < 0.80:
        return "Peak"
    return "Convergence"


def _slope(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    # Lightweight slope: last-first over intervals.
    return (values[-1] - values[0]) / max(1, len(values) - 1)


def build_forecast(
    lattice: Dict[str, Any],
    ci_history: List[Dict[str, Any]],
    flow_profile: Dict[str, Any],
    steering: Dict[str, Any],
    drift_summary: Dict[str, Any],
    starmap_summary: Dict[str, Any],
    horizon: int = 7,
) -> Dict[str, Any]:
    metrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    center = metrics.get("center_of_mass", {}) if isinstance(metrics.get("center_of_mass"), dict) else {}

    history_ci = [_safe_float(r.get("ci"), 0.0) for r in ci_history[-10:] if isinstance(r, dict)]
    ci_last = history_ci[-1] if history_ci else _safe_float(0.0)
    slope_ci = _slope(history_ci)

    tension_last = _safe_float(metrics.get("tension"), 0.0)
    cohesion_last = _safe_float(metrics.get("cohesion"), 0.0)
    entropy_last = _safe_float(metrics.get("entropy"), 0.0)

    com_signal_last = _safe_float(center.get("signal"), 0.0)
    com_constraint_last = _safe_float(center.get("constraint"), 0.0)
    com_delta_last = _safe_float(center.get("delta"), 0.0)

    ratio = flow_profile.get("ratio", {}) if isinstance(flow_profile.get("ratio"), dict) else {}
    novelty_rate = _safe_float(ratio.get("novelty"), 0.0)

    status_counts_law = (
        drift_summary.get("status_counts", {})
        if isinstance(drift_summary.get("status_counts"), dict)
        else {}
    )
    total_laws = max(1.0, sum(_safe_float(v, 0.0) for v in status_counts_law.values()))
    growing_law_ratio = _safe_float(status_counts_law.get("GROWING"), 0.0) / total_laws

    status_counts_concept = (
        starmap_summary.get("status_counts", {})
        if isinstance(starmap_summary.get("status_counts"), dict)
        else {}
    )
    total_concepts = max(1.0, sum(_safe_float(v, 0.0) for v in status_counts_concept.values()))
    decline_ratio = _safe_float(starmap_summary.get("decline_ratio"), -1.0)
    if decline_ratio < 0:
        decline_ratio = (
            _safe_float(status_counts_concept.get("DECLINE"), 0.0)
            + _safe_float(status_counts_concept.get("RETIRED"), 0.0)
        ) / total_concepts

    forecast: List[Dict[str, Any]] = []
    for i in range(1, horizon + 1):
        ci_pred = ci_last + slope_ci * i + 0.4 * com_signal_last - 0.2 * tension_last
        ci_pred = _clamp01(ci_pred)

        tension_pred = tension_last * (0.90**i) - 0.05 * com_constraint_last + 0.03 * com_delta_last
        tension_pred = _clamp01(tension_pred)

        cohesion_pred = cohesion_last + 0.6 * growing_law_ratio * i - 0.3 * decline_ratio * i
        cohesion_pred = _clamp01(cohesion_pred)

        entropy_pred = max(0.0, entropy_last - 0.1 * i + 0.05 * novelty_rate)
        entropy_pred = _clamp01(entropy_pred)

        com_signal = _clamp01(com_signal_last + 0.2 * slope_ci)
        com_constraint = com_constraint_last * max(0.0, 1.0 - 0.1 * i)
        com_delta = com_delta_last + 0.05 * novelty_rate * i
        com_delta = max(-1.0, min(1.0, com_delta))

        forecast.append(
            {
                "step": i,
                "ci": round(ci_pred, 4),
                "tension": round(tension_pred, 4),
                "cohesion": round(cohesion_pred, 4),
                "entropy": round(entropy_pred, 4),
                "phase": _phase(ci_pred),
                "center_of_mass": {
                    "signal": round(com_signal, 4),
                    "constraint": round(com_constraint, 4),
                    "delta": round(com_delta, 4),
                },
            }
        )

    growth_probability = sum(1 for x in forecast if _safe_float(x.get("ci"), 0.0) >= 0.40) / max(1, horizon)
    peak_probability = sum(1 for x in forecast if _safe_float(x.get("ci"), 0.0) >= 0.60) / max(1, horizon)
    decline_risk = (
        sum(_safe_float(x.get("tension"), 0.0) for x in forecast) / max(1, horizon)
    ) * 0.25
    decline_risk = _clamp01(decline_risk)

    phase_shift = ""
    for x in forecast:
        if _safe_float(x.get("ci"), 0.0) >= 0.40:
            phase_shift = f"-> Growth ({int(_safe_float(x.get('step'), 0))} cycles)"
            break
    if not phase_shift:
        phase_shift = "none"

    return {
        "horizon": horizon,
        "forecast": forecast,
        "summary": {
            "growth_probability": round(growth_probability, 4),
            "peak_probability": round(peak_probability, 4),
            "decline_risk": round(decline_risk, 4),
            "expected_phase_shift": phase_shift,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Forecast.")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-index-history-jsonl", default="no_stall/research/civilization_index_history.jsonl")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--concept-starmap-summary-json", default="no_stall/research/concept_starmap_summary.json")
    parser.add_argument("--horizon", type=int, default=7)
    parser.add_argument("--output-json", default="no_stall/research/civilization_forecast.json")
    args = parser.parse_args()

    lattice = _read_json(Path(args.civilization_lattice_json))
    history = _read_jsonl(Path(args.civilization_index_history_jsonl))
    flow = _read_json(Path(args.insight_flow_profile_json))
    steering = _read_json(Path(args.insight_steering_profile_json))
    drift = _read_json(Path(args.law_drift_summary_json))
    starmap = _read_json(Path(args.concept_starmap_summary_json))

    payload = build_forecast(
        lattice=lattice,
        ci_history=history,
        flow_profile=flow,
        steering=steering,
        drift_summary=drift,
        starmap_summary=starmap,
        horizon=max(1, args.horizon),
    )
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_forecast_json={out}")
    print(f"forecast_horizon={payload.get('horizon', 0)}")


if __name__ == "__main__":
    main()
