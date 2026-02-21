"""Civilization Judge Layer engine (32nd line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _phase(ci: float) -> str:
    if ci < 0.20:
        return "Recovery"
    if ci < 0.40:
        return "Stability"
    if ci < 0.60:
        return "Growth"
    if ci < 0.80:
        return "Peak"
    return "Convergence"


def _judge_level(ci: float, entropy: float, decline_risk: float, tension: float, novelty: float) -> Tuple[int, str]:
    if ci < 0.18 and entropy > 0.22 and decline_risk > 0.3:
        return 0, "Critical"
    if ci < 0.25 or tension > 0.8 or novelty < 0.03:
        return 1, "Warning"
    if ci > 0.40 and entropy < 0.18 and tension < 0.6:
        return 3, "Growing"
    return 2, "Stable"


def _phase_prediction(forecast_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    next_3 = forecast_rows[:3]
    phases = [str(x.get("phase", "")) for x in next_3]
    cis = [_safe_float(x.get("ci"), 0.0) for x in next_3]
    return {
        "next_3_phases": phases,
        "next_3_ci": [round(v, 4) for v in cis],
        "dominant_phase": max(set(phases), key=phases.count) if phases else "Stability",
    }


def build_judge(
    ci_data: Dict[str, Any],
    lattice: Dict[str, Any],
    forecast: Dict[str, Any],
    navigation: Dict[str, Any],
    actuator: Dict[str, Any],
    autodrive: Dict[str, Any],
    flow: Dict[str, Any],
    drift: Dict[str, Any],
    starmap: Dict[str, Any],
    history_rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    ci = _safe_float(ci_data.get("ci"), 0.0)
    ci_phase = str(ci_data.get("phase", _phase(ci)))

    lmetrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    tension = _safe_float(lmetrics.get("tension"), 0.0)
    cohesion = _safe_float(lmetrics.get("cohesion"), 0.0)
    entropy = _safe_float(lmetrics.get("entropy"), 0.0)

    fsum = forecast.get("summary", {}) if isinstance(forecast.get("summary"), dict) else {}
    decline_risk = _safe_float(fsum.get("decline_risk"), 0.0)
    growth_prob = _safe_float(fsum.get("growth_probability"), 0.0)
    forecast_rows = forecast.get("forecast", []) if isinstance(forecast.get("forecast"), list) else []

    flow_rate = _safe_float(flow.get("flow_rate"), 0.0)
    flow_ratio = flow.get("ratio", {}) if isinstance(flow.get("ratio"), dict) else {}
    novelty_rate = _safe_float(flow_ratio.get("novelty"), 0.0)

    dcounts = drift.get("status_counts", {}) if isinstance(drift.get("status_counts"), dict) else {}
    total_laws = max(1.0, sum(_safe_float(v, 0.0) for v in dcounts.values()))
    drift_instability = (
        _safe_float(dcounts.get("DECLINE"), 0.0) + _safe_float(dcounts.get("RETIRED"), 0.0)
    ) / total_laws

    nav_vec = navigation.get("navigation_vector", {}) if isinstance(navigation.get("navigation_vector"), dict) else {}
    auto_mode = str(autodrive.get("mode", ""))
    nav_alignment = _clip(
        (_safe_float(nav_vec.get("signal"), 0.0) + _safe_float(nav_vec.get("constraint"), 0.0) + _safe_float(nav_vec.get("delta"), 0.0))
        / 3.0,
        0.0,
        1.0,
    )

    lattice_score = _clip(0.5 * cohesion + 0.3 * (1.0 - tension) + 0.2 * (1.0 - entropy), 0.0, 1.0)
    judge_score = (
        0.35 * _clip(ci, 0.0, 1.0)
        + 0.20 * lattice_score
        + 0.15 * (1.0 - drift_instability)
        + 0.15 * (1.0 - decline_risk)
        + 0.15 * nav_alignment
    )
    judge_score = _clip(judge_score, 0.0, 1.0)
    level_num, level_name = _judge_level(ci, entropy, decline_risk, tension, novelty_rate)

    # Nonlinear detection
    prev_ci = ci
    prev_flow = flow_rate
    if history_rows:
        prev_ci = _safe_float(history_rows[-1].get("ci"), ci)
        prev_flow = _safe_float(history_rows[-1].get("flow_rate"), flow_rate)
    ci_drop = (prev_ci - ci) >= 0.05
    flow_spike = abs(flow_rate - prev_flow) >= 0.20
    nonlinear = ci_drop and flow_spike and entropy > 0.22 and drift_instability > 0.45

    # Feedback vector for Auto-Drive
    priority_adjust = 0.10 if growth_prob < 0.20 else 0.0
    novelty_adjust = 0.08 if entropy < 0.10 else 0.0
    repair_adjust = 0.12 if ci < 0.25 else 0.0

    navigation_misalignment = 1.0 - nav_alignment
    signal_adjust = 0.05 if navigation_misalignment > 0.3 else 0.0
    constraint_adjust = 0.06 if drift_instability > 0.45 else 0.0
    delta_adjust = -0.04 if entropy > 0.22 else 0.0

    generation_adjust = 0.0
    if flow_rate > 0.60:
        generation_adjust = -0.10
    elif flow_rate < 0.35:
        generation_adjust = 0.10

    # Cap adjustments
    priority_adjust = _clip(priority_adjust, -0.15, 0.15)
    novelty_adjust = _clip(novelty_adjust, -0.15, 0.15)
    repair_adjust = _clip(repair_adjust, -0.15, 0.15)
    signal_adjust = _clip(signal_adjust, -0.15, 0.15)
    constraint_adjust = _clip(constraint_adjust, -0.15, 0.15)
    delta_adjust = _clip(delta_adjust, -0.15, 0.15)
    generation_adjust = _clip(generation_adjust, -0.15, 0.15)

    if nonlinear:
        repair_adjust = max(repair_adjust, 0.15)
        novelty_adjust = min(novelty_adjust, -0.10)
        generation_adjust = min(generation_adjust, -0.10)

    risk_factors: List[str] = []
    if ci < 0.25:
        risk_factors.append("low_ci")
    if tension > 0.8:
        risk_factors.append("high_tension")
    if entropy > 0.22:
        risk_factors.append("high_entropy")
    if drift_instability > 0.45:
        risk_factors.append("drift_instability")
    if decline_risk > 0.30:
        risk_factors.append("forecast_decline_risk")
    if flow_rate > 0.60 or flow_rate < 0.35:
        risk_factors.append("flow_out_of_band")
    if nonlinear:
        risk_factors.append("nonlinear_event")

    improvement_factors: List[str] = []
    if growth_prob < 0.30:
        improvement_factors.append("increase_growth_bias")
    if cohesion < 0.15:
        improvement_factors.append("improve_cohesion")
    if novelty_rate < 0.03:
        improvement_factors.append("raise_novelty")
    if nav_alignment < 0.2:
        improvement_factors.append("align_navigation_vector")
    if auto_mode == "Recovery":
        improvement_factors.append("keep_repair_heavy")

    phase_pred = _phase_prediction(forecast_rows)
    phase_probs = {
        "Growth": round(growth_prob, 4),
        "Stability": round(_clip(1.0 - decline_risk - growth_prob, 0.0, 1.0), 4),
        "Recovery": round(_clip(1.0 - ci, 0.0, 1.0), 4),
        "Decline": round(_clip(decline_risk, 0.0, 1.0), 4),
        "Nonlinear": 1.0 if nonlinear else 0.0,
    }

    ts = datetime.now(timezone.utc).isoformat()
    output = {
        "cycle_id": f"judge_{ts}",
        "timestamp": ts,
        "judge_level": {"level": level_num, "name": level_name},
        "judge_score": round(judge_score, 4),
        "current_phase": ci_phase,
        "phase_prediction": {
            "distribution": phase_probs,
            "next_3": phase_pred,
        },
        "nonlinear": nonlinear,
        "feedback_vector": {
            "mix_adjust": {
                "priority_adjust": round(priority_adjust, 4),
                "novelty_adjust": round(novelty_adjust, 4),
                "repair_adjust": round(repair_adjust, 4),
            },
            "steering_adjust": {
                "signal_adjust": round(signal_adjust, 4),
                "constraint_adjust": round(constraint_adjust, 4),
                "delta_adjust": round(delta_adjust, 4),
            },
            "generation_adjust": round(generation_adjust, 4),
            "override_mode": "Recovery" if nonlinear else "none",
        },
        "risk_factors": risk_factors[:5],
        "improvement_factors": improvement_factors[:5],
        "metrics": {
            "ci": round(ci, 4),
            "tension": round(tension, 4),
            "cohesion": round(cohesion, 4),
            "entropy": round(entropy, 4),
            "flow_rate": round(flow_rate, 4),
            "drift_instability": round(drift_instability, 4),
            "decline_risk": round(decline_risk, 4),
            "growth_probability": round(growth_prob, 4),
            "navigation_alignment": round(nav_alignment, 4),
        },
    }

    summary = {
        "judge_level": output["judge_level"],
        "judge_score": output["judge_score"],
        "nonlinear": nonlinear,
        "phase_prediction": output["phase_prediction"],
        "feedback_vector": output["feedback_vector"],
        "risk_factors": output["risk_factors"],
        "improvement_factors": output["improvement_factors"],
    }
    history = {
        "timestamp": ts,
        "ci": round(ci, 4),
        "flow_rate": round(flow_rate, 4),
        "judge_score": output["judge_score"],
        "judge_level": output["judge_level"]["name"],
        "nonlinear": nonlinear,
        "phase_prediction": output["phase_prediction"]["next_3"]["dominant_phase"],
    }
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Judge Layer engine.")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--civilization-actuator-output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--civilization-autodrive-output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--concept-starmap-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_judge_history.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_judge_summary.json")
    args = parser.parse_args()

    ci = _read_json(Path(args.civilization_index_json))
    lattice = _read_json(Path(args.civilization_lattice_json))
    forecast = _read_json(Path(args.civilization_forecast_json))
    nav = _read_json(Path(args.civilization_navigation_json))
    actuator = _read_json(Path(args.civilization_actuator_output_json))
    autodrive = _read_json(Path(args.civilization_autodrive_output_json))
    flow = _read_json(Path(args.insight_flow_profile_json))
    drift = _read_json(Path(args.law_drift_summary_json))
    starmap = _read_json(Path(args.concept_starmap_json))
    history_rows = _read_jsonl(Path(args.history_jsonl))

    result = build_judge(
        ci_data=ci,
        lattice=lattice,
        forecast=forecast,
        navigation=nav,
        actuator=actuator,
        autodrive=autodrive,
        flow=flow,
        drift=drift,
        starmap=starmap,
        history_rows=history_rows,
    )

    out = Path(args.output_json)
    out_summary = Path(args.output_summary_json)
    hist = Path(args.history_jsonl)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_summary.write_text(json.dumps(result["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(result["history"], ensure_ascii=False) + "\n")

    print(f"civilization_judge_output_json={out}")
    print(f"civilization_judge_summary_json={out_summary}")
    print(f"civilization_judge_history_jsonl={hist}")


if __name__ == "__main__":
    main()
