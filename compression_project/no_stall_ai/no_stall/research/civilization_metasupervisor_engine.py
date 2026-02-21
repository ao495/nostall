"""Civilization Meta-Supervisor engine (33rd line)."""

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


def _normalize_scores(scores: Dict[str, float]) -> Dict[str, float]:
    total = sum(max(0.0, v) for v in scores.values())
    if total <= 1e-9:
        n = len(scores)
        return {k: round(1.0 / n, 4) for k in scores}
    return {k: round(max(0.0, v) / total, 4) for k, v in scores.items()}


def _ci_trend(ci_history: List[Dict[str, Any]]) -> Tuple[float, float]:
    vals = [_safe_float(x.get("ci"), 0.0) for x in ci_history[-30:] if isinstance(x, dict)]
    if not vals:
        return 0.0, 0.0
    slope = (vals[-1] - vals[0]) / max(1, len(vals) - 1)
    mean = sum(vals) / len(vals)
    return slope, mean


def _phase_plan(meta_phase: str) -> Dict[str, Any]:
    if meta_phase == "Exploration":
        return {
            "phase": meta_phase,
            "insight_strategy": "increase_novelty_slightly",
            "structure_strategy": "expand_concepts",
            "law_strategy": "enable_new_law_patterns",
            "risk_control": "monitor_entropy",
        }
    if meta_phase == "Consolidation":
        return {
            "phase": meta_phase,
            "insight_strategy": "repair_and_refine",
            "structure_strategy": "merge_redundant_clusters",
            "law_strategy": "reduce_drift_noise",
            "risk_control": "stabilize_lattice",
        }
    if meta_phase == "Optimization":
        return {
            "phase": meta_phase,
            "insight_strategy": "precision_tuning",
            "structure_strategy": "fine_grain_rebalancing",
            "law_strategy": "remove_weak_laws",
            "risk_control": "hold_entropy_band",
        }
    if meta_phase == "Expansion":
        return {
            "phase": meta_phase,
            "insight_strategy": "scale_priority_and_novelty",
            "structure_strategy": "grow_strong_clusters",
            "law_strategy": "amplify_growing_laws",
            "risk_control": "guard_overdrive",
        }
    return {
        "phase": "Preservation",
        "insight_strategy": "keep_stable",
        "structure_strategy": "preserve_core_structure",
        "law_strategy": "freeze_high_value_laws",
        "risk_control": "limit_all_variation",
    }


def build_metasupervisor(
    judge: Dict[str, Any],
    autodrive: Dict[str, Any],
    actuator: Dict[str, Any],
    ci_history: List[Dict[str, Any]],
    lattice: Dict[str, Any],
    drift: Dict[str, Any],
    flow: Dict[str, Any],
    starmap: Dict[str, Any],
    navigation: Dict[str, Any],
    forecast: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    ci_slope, ci_mean = _ci_trend(ci_history)
    ci_current = _safe_float(ci_history[-1].get("ci"), ci_mean) if ci_history else ci_mean

    lmetrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    tension = _safe_float(lmetrics.get("tension"), 0.0)
    cohesion = _safe_float(lmetrics.get("cohesion"), 0.0)
    entropy = _safe_float(lmetrics.get("entropy"), 0.0)

    flow_rate = _safe_float(flow.get("flow_rate"), 0.0)
    flow_ratio = flow.get("ratio", {}) if isinstance(flow.get("ratio"), dict) else {}
    novelty_rate = _safe_float(flow_ratio.get("novelty"), 0.0)

    dcounts = drift.get("status_counts", {}) if isinstance(drift.get("status_counts"), dict) else {}
    total_laws = max(1.0, sum(_safe_float(v, 0.0) for v in dcounts.values()))
    drift_instability = (_safe_float(dcounts.get("DECLINE"), 0.0) + _safe_float(dcounts.get("RETIRED"), 0.0)) / total_laws
    growing_ratio = _safe_float(dcounts.get("GROWING"), 0.0) / total_laws

    meta = starmap.get("meta", {}) if isinstance(starmap.get("meta"), dict) else {}
    concept_count = int(_safe_float(meta.get("concept_count"), 0.0))
    status_counts = meta.get("status_counts", {}) if isinstance(meta.get("status_counts"), dict) else {}
    active_statuses = len([k for k, v in status_counts.items() if _safe_float(v, 0.0) > 0])
    starmap_sparse = 1.0 if concept_count < 10 else 0.0

    fsum = forecast.get("summary", {}) if isinstance(forecast.get("summary"), dict) else {}
    growth_prob = _safe_float(fsum.get("growth_probability"), 0.0)
    decline_risk = _safe_float(fsum.get("decline_risk"), 0.0)
    forecast_stable = 1.0 - decline_risk

    nav_vec = navigation.get("navigation_vector", {}) if isinstance(navigation.get("navigation_vector"), dict) else {}
    nav_strength = (
        _safe_float(nav_vec.get("signal"), 0.0)
        + _safe_float(nav_vec.get("constraint"), 0.0)
        + _safe_float(nav_vec.get("delta"), 0.0)
    ) / 3.0

    exploration_score = _clip((0.4 * (1.0 if novelty_rate < 0.08 else 0.2) + 0.3 * (1.0 - entropy) + 0.3 * starmap_sparse), 0.0, 1.0)
    consolidation_score = _clip((0.55 * drift_instability + 0.45 * entropy), 0.0, 1.0)
    optimization_score = _clip((0.5 * max(0.0, ci_slope * 20) + 0.5 * forecast_stable), 0.0, 1.0)
    expansion_score = _clip((0.6 * growth_prob + 0.4 * growing_ratio), 0.0, 1.0)
    preservation_score = _clip((0.6 * (1.0 if ci_current > 0.55 else 0.2) + 0.4 * (1.0 - tension)), 0.0, 1.0)

    phase_scores = {
        "Exploration": exploration_score,
        "Consolidation": consolidation_score,
        "Optimization": optimization_score,
        "Expansion": expansion_score,
        "Preservation": preservation_score,
    }
    meta_phase = max(phase_scores, key=phase_scores.get)
    meta_confidence = _normalize_scores(phase_scores).get(meta_phase, 0.0)

    plan = _phase_plan(meta_phase)
    warnings: List[str] = []
    if decline_risk > 0.3:
        warnings.append("forecast_decline_risk_high")
    if drift_instability > 0.45:
        warnings.append("drift_instability_high")
    if entropy > 0.22:
        warnings.append("entropy_high")
    if flow_rate > 0.60 or flow_rate < 0.30:
        warnings.append("flow_out_of_band")

    # Long-term bias
    if meta_phase == "Exploration":
        insight_mix = {"priority": 0.10, "novelty": 0.15, "repair": -0.05}
        steering_bias = {"signal": 0.03, "constraint": -0.02, "delta": 0.01}
        generation_scale = 0.20
        stabilizer_bias = {"repair_boost": 0.00, "signal_boost": 0.05}
    elif meta_phase == "Consolidation":
        insight_mix = {"priority": 0.00, "novelty": -0.05, "repair": 0.10}
        steering_bias = {"signal": -0.02, "constraint": 0.05, "delta": -0.02}
        generation_scale = -0.10
        stabilizer_bias = {"repair_boost": 0.05, "signal_boost": 0.00}
    elif meta_phase == "Optimization":
        insight_mix = {"priority": 0.03, "novelty": 0.00, "repair": 0.00}
        steering_bias = {"signal": 0.02, "constraint": 0.02, "delta": 0.01}
        generation_scale = 0.05
        stabilizer_bias = {"repair_boost": 0.00, "signal_boost": 0.02}
    elif meta_phase == "Expansion":
        insight_mix = {"priority": 0.20, "novelty": 0.10, "repair": -0.05}
        steering_bias = {"signal": 0.05, "constraint": -0.02, "delta": 0.03}
        generation_scale = 0.30
        stabilizer_bias = {"repair_boost": 0.00, "signal_boost": 0.05}
    else:  # Preservation
        insight_mix = {"priority": 0.00, "novelty": -0.03, "repair": 0.03}
        steering_bias = {"signal": 0.00, "constraint": 0.01, "delta": -0.01}
        generation_scale = 0.00
        stabilizer_bias = {"repair_boost": 0.02, "signal_boost": 0.00}

    # hard bounds
    insight_mix = {k: round(_clip(v, -0.20, 0.20), 4) for k, v in insight_mix.items()}
    steering_bias = {k: round(_clip(v, -0.10, 0.10), 4) for k, v in steering_bias.items()}
    generation_scale = round(_clip(generation_scale, -0.30, 0.30), 4)
    stabilizer_bias = {k: round(_clip(v, -0.10, 0.10), 4) for k, v in stabilizer_bias.items()}

    consolidation_plan = {
        "law_merge_candidates": max(0, int(drift_instability * 10)),
        "cluster_merge_recommended": bool(active_statuses > 3 and entropy > 0.15),
        "target_entropy_band": [0.08, 0.18],
    }
    expansion_plan = {
        "priority_boost_candidate": round(max(0.0, growth_prob * 0.2), 4),
        "generation_scale_candidate": round(max(0.0, generation_scale), 4),
        "focus_signal": round(max(0.0, nav_strength), 4),
    }

    output = {
        "timestamp": ts,
        "meta_phase": meta_phase,
        "meta_phase_scores": {k: round(v, 4) for k, v in phase_scores.items()},
        "meta_confidence_score": round(meta_confidence, 4),
        "evolution_plan": plan,
        "long_term_bias": {
            "insight_mix": insight_mix,
            "steering": steering_bias,
            "generation": {"scale": generation_scale},
            "stabilizer": stabilizer_bias,
        },
        "consolidation_plan": consolidation_plan,
        "expansion_plan": expansion_plan,
        "warnings": warnings,
        "trend_snapshot": {
            "ci_current": round(ci_current, 4),
            "ci_slope": round(ci_slope, 6),
            "tension": round(tension, 4),
            "cohesion": round(cohesion, 4),
            "entropy": round(entropy, 4),
            "drift_instability": round(drift_instability, 4),
            "growth_probability": round(growth_prob, 4),
            "decline_risk": round(decline_risk, 4),
            "flow_rate": round(flow_rate, 4),
        },
    }

    summary = {
        "meta_phase": meta_phase,
        "meta_confidence_score": output["meta_confidence_score"],
        "evolution_plan": plan,
        "long_term_bias": output["long_term_bias"],
        "warnings": warnings,
        "trend_snapshot": output["trend_snapshot"],
    }
    history = {
        "timestamp": ts,
        "meta_phase": meta_phase,
        "meta_confidence_score": output["meta_confidence_score"],
        "ci_current": output["trend_snapshot"]["ci_current"],
        "ci_slope": output["trend_snapshot"]["ci_slope"],
        "warnings": warnings,
    }
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Meta-Supervisor engine.")
    parser.add_argument("--civilization-judge-output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--civilization-autodrive-output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--civilization-actuator-output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--civilization-index-history-jsonl", default="no_stall/research/civilization_index_history.jsonl")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--concept-starmap-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--civilization-forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_metasupervisor_history.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_metasupervisor_output.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_metasupervisor_summary.json")
    args = parser.parse_args()

    judge = _read_json(Path(args.civilization_judge_output_json))
    autodrive = _read_json(Path(args.civilization_autodrive_output_json))
    actuator = _read_json(Path(args.civilization_actuator_output_json))
    ci_history = _read_jsonl(Path(args.civilization_index_history_jsonl))
    lattice = _read_json(Path(args.civilization_lattice_json))
    drift = _read_json(Path(args.law_drift_summary_json))
    flow = _read_json(Path(args.insight_flow_profile_json))
    starmap = _read_json(Path(args.concept_starmap_json))
    navigation = _read_json(Path(args.civilization_navigation_json))
    forecast = _read_json(Path(args.civilization_forecast_json))

    result = build_metasupervisor(
        judge=judge,
        autodrive=autodrive,
        actuator=actuator,
        ci_history=ci_history,
        lattice=lattice,
        drift=drift,
        flow=flow,
        starmap=starmap,
        navigation=navigation,
        forecast=forecast,
    )

    out = Path(args.output_json)
    out_summary = Path(args.output_summary_json)
    hist = Path(args.history_jsonl)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_summary.write_text(json.dumps(result["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(result["history"], ensure_ascii=False) + "\n")

    print(f"civilization_metasupervisor_output_json={out}")
    print(f"civilization_metasupervisor_summary_json={out_summary}")
    print(f"civilization_metasupervisor_history_jsonl={hist}")


if __name__ == "__main__":
    main()
