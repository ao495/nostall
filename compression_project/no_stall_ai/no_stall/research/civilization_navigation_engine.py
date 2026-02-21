"""Civilization Navigation engine (29th line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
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


def _next_phase(phase: str) -> str:
    seq = ["Recovery", "Stabilize", "Growth", "Peak", "Convergence"]
    if phase not in seq:
        return "Stabilize"
    idx = seq.index(phase)
    return seq[min(len(seq) - 1, idx + 1)]


def build_navigation(
    forecast: Dict[str, Any],
    lattice: Dict[str, Any],
    stabilizer: Dict[str, Any],
    ci_data: Dict[str, Any],
    priority_ranked: List[Dict[str, Any]],
    flow_profile: Dict[str, Any],
) -> Dict[str, Any]:
    forecast_rows = forecast.get("forecast", []) if isinstance(forecast.get("forecast"), list) else []
    forecast_summary = forecast.get("summary", {}) if isinstance(forecast.get("summary"), dict) else {}
    lattice_metrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    nodes = lattice.get("nodes", []) if isinstance(lattice.get("nodes"), list) else []
    edges = lattice.get("edges", []) if isinstance(lattice.get("edges"), list) else []

    growth_probability = _safe_float(forecast_summary.get("growth_probability"), 0.0)
    decline_risk = _safe_float(forecast_summary.get("decline_risk"), 0.0)
    expected_phase_shift = str(forecast_summary.get("expected_phase_shift", "none"))

    # Bottleneck vector from forecast dynamics.
    if forecast_rows:
        avg_tension = sum(_safe_float(x.get("tension"), 0.0) for x in forecast_rows) / len(forecast_rows)
        avg_entropy = sum(_safe_float(x.get("entropy"), 0.0) for x in forecast_rows) / len(forecast_rows)
        avg_cohesion = sum(_safe_float(x.get("cohesion"), 0.0) for x in forecast_rows) / len(forecast_rows)
        avg_signal = (
            sum(_safe_float((x.get("center_of_mass", {}) if isinstance(x.get("center_of_mass"), dict) else {}).get("signal"), 0.0) for x in forecast_rows)
            / len(forecast_rows)
        )
    else:
        avg_tension = avg_entropy = avg_cohesion = avg_signal = 0.0

    bottleneck_vector = {
        "signal": _clamp01((1.0 - growth_probability) * 0.5 + avg_tension * 0.3 + max(0.0, 0.2 - avg_signal)),
        "constraint": _clamp01(avg_tension * 0.5 + (1.0 - avg_cohesion) * 0.5),
        "delta": _clamp01(avg_entropy * 0.6 + (1.0 - growth_probability) * 0.4),
    }

    # Lattice center.
    center = lattice_metrics.get("center_of_mass", {}) if isinstance(lattice_metrics.get("center_of_mass"), dict) else {}
    center_signal = _safe_float(center.get("signal"), 0.0)
    center_constraint = _safe_float(center.get("constraint"), 0.0)
    center_delta = _safe_float(center.get("delta"), 0.0)

    # Steering fallback chain.
    steering_signal = _safe_float(
        stabilizer.get("state", {}).get("signal_strength") if isinstance(stabilizer.get("state"), dict) else None,
        0.0,
    )
    steering_constraint = _safe_float(
        stabilizer.get("state", {}).get("constraint_strength") if isinstance(stabilizer.get("state"), dict) else None,
        0.0,
    )
    steering_delta = _safe_float(
        stabilizer.get("state", {}).get("delta_strength") if isinstance(stabilizer.get("state"), dict) else None,
        0.0,
    )

    repair_vector = stabilizer.get("repair_vector", {}) if isinstance(stabilizer.get("repair_vector"), dict) else {}
    repair_boost = _safe_float(repair_vector.get("repair_boost"), 0.0)
    repair_signal_boost = _safe_float(repair_vector.get("signal_boost"), 0.0)
    repair_constraint_boost = _safe_float(repair_vector.get("constraint_boost"), 0.0)
    repair_delta_adjust = _safe_float(repair_vector.get("delta_adjust"), 0.0)

    nav_signal = (
        0.40 * steering_signal
        + 0.30 * (-bottleneck_vector["signal"])
        + 0.15 * repair_signal_boost
        + 0.15 * center_signal
    )
    nav_constraint = (
        0.40 * steering_constraint
        + 0.30 * (-bottleneck_vector["constraint"])
        + 0.15 * repair_constraint_boost
        + 0.15 * center_constraint
    )
    nav_delta = (
        0.40 * steering_delta
        + 0.30 * (-bottleneck_vector["delta"])
        + 0.20 * repair_delta_adjust
        + 0.10 * center_delta
    )
    nav_vector = {
        "signal": round(_clamp01(nav_signal), 4),
        "constraint": round(_clamp01(nav_constraint), 4),
        "delta": round(_clamp01(nav_delta), 4),
    }

    # Node scoring for intervention.
    degree: Dict[str, int] = {}
    for e in edges:
        if not isinstance(e, dict):
            continue
        s = str(e.get("source", "")).strip()
        t = str(e.get("target", "")).strip()
        if s:
            degree[s] = degree.get(s, 0) + 1
        if t:
            degree[t] = degree.get(t, 0) + 1
    max_deg = max(1, max(degree.values()) if degree else 1)
    tension_scores: List[float] = []
    node_rows: List[Dict[str, Any]] = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        nid = str(n.get("id", "")).strip()
        if not nid:
            continue
        centrality = degree.get(nid, 0) / max_deg
        flow = n.get("flow", {}) if isinstance(n.get("flow"), dict) else {}
        repair_flow = _safe_float(flow.get("repair"), 0.0)
        drift_decline = 1.0 if str(n.get("drift", "")).upper() == "DECLINE" else 0.0
        low_strength = 1.0 if _safe_float(n.get("strength"), 0.0) < 0.4 else 0.0
        tension_contrib = _clamp01(0.5 * repair_flow + 0.3 * drift_decline + 0.2 * low_strength)
        cluster_core = bool(n.get("type") == "concept" and degree.get(nid, 0) >= 1)
        node_rows.append(
            {
                "id": nid,
                "type": str(n.get("type", "")),
                "centrality": round(centrality, 4),
                "tension_contribution": round(tension_contrib, 4),
                "cluster_core": cluster_core,
                "strength": round(_safe_float(n.get("strength"), 0.0), 4),
            }
        )
        tension_scores.append(tension_contrib)
    avg_tension_node = sum(tension_scores) / max(1, len(tension_scores))
    critical = [
        n
        for n in node_rows
        if n["centrality"] > 0.15 or n["tension_contribution"] > avg_tension_node or n["cluster_core"]
    ]
    critical = sorted(critical, key=lambda x: (x["tension_contribution"], x["centrality"]), reverse=True)[:10]
    critical_ids = [x["id"] for x in critical]

    # Mix and impact.
    ratio = flow_profile.get("ratio", {}) if isinstance(flow_profile.get("ratio"), dict) else {}
    flow_rate = _safe_float(flow_profile.get("flow_rate"), 0.0)
    mix_priority = _clamp01(flow_rate * nav_vector["signal"])
    mix_novelty = _clamp01(0.5 * nav_vector["delta"])
    mix_repair = _clamp01(0.6 * repair_boost)
    mix_sum = max(1e-9, mix_priority + mix_novelty + mix_repair)
    insight_mix = {
        "priority": round(mix_priority / mix_sum, 4),
        "novelty": round(mix_novelty / mix_sum, 4),
        "repair": round(mix_repair / mix_sum, 4),
    }

    ci = _safe_float(ci_data.get("ci"), 0.0)
    phase_now = str(ci_data.get("phase", _phase(ci)))
    base_priority = 0.0
    if priority_ranked:
        vals = [_safe_float(r.get("priority"), 0.0) for r in priority_ranked[:10] if isinstance(r, dict)]
        if vals:
            base_priority = sum(vals) / len(vals)

    ci_shift = _clamp01(0.06 * nav_vector["signal"] + 0.05 * nav_vector["delta"] + 0.03 * base_priority) - 0.02 * decline_risk
    ci_shift = round(max(-1.0, min(1.0, ci_shift)), 4)
    phase_transition_likelihood = round(_clamp01(growth_probability + max(0.0, ci_shift)), 4)
    risk_reduction = round(_clamp01(0.2 * mix_repair + 0.1 * nav_vector["constraint"]), 4)

    recommended_actions = [
        f"Repair cluster {critical_ids[0] if critical_ids else 'core'} を優先的に強化せよ。",
        f"Signal vector を +{nav_vector['signal']:.3f} に向ける Insight を生成せよ。",
        "Novelty は抑制しつつ、Critical Node への集中を維持せよ。",
    ]

    navigation_json = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "input_state": {
            "current_phase": phase_now,
            "current_ci": round(ci, 4),
            "expected_phase_shift": expected_phase_shift,
            "decline_risk": round(decline_risk, 4),
            "growth_probability": round(growth_probability, 4),
        },
        "bottleneck_vector": {
            "signal": round(bottleneck_vector["signal"], 4),
            "constraint": round(bottleneck_vector["constraint"], 4),
            "delta": round(bottleneck_vector["delta"], 4),
        },
        "navigation_vector": nav_vector,
        "critical_nodes": critical_ids,
        "recommended_insight_mix": insight_mix,
        "expected_impact": {
            "ci_shift": ci_shift,
            "phase_transition_likelihood": phase_transition_likelihood,
            "risk_reduction": risk_reduction,
        },
        "recommended_actions": recommended_actions,
        "next_best_phase": _next_phase(phase_now),
    }

    summary_json = {
        "navigation_vector": nav_vector,
        "critical_nodes": critical_ids[:5],
        "insight_mix": insight_mix,
        "forecast_impact": {
            "ci_shift": ci_shift,
            "risk_reduction": risk_reduction,
            "phase_likelihood": {
                "Growth": phase_transition_likelihood,
                "Peak": round(_clamp01(phase_transition_likelihood * 0.2), 4),
            },
        },
        "recommended_actions": recommended_actions,
    }

    return {
        "navigation": navigation_json,
        "nodes": {"critical_nodes": critical, "average_tension_contribution": round(avg_tension_node, 4)},
        "summary": summary_json,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute Civilization Navigation.")
    parser.add_argument("--civilization-forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-stabilizer-profile-json", default="no_stall/research/civilization_stabilizer_profile.json")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--insight-priority-ranked-jsonl", default="no_stall/research/insight_priority_ranked.jsonl")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--output-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--output-nodes-json", default="no_stall/research/civilization_navigation_nodes.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_navigation_summary.json")
    args = parser.parse_args()

    forecast = _read_json(Path(args.civilization_forecast_json))
    lattice = _read_json(Path(args.civilization_lattice_json))
    stabilizer = _read_json(Path(args.civilization_stabilizer_profile_json))
    ci_data = _read_json(Path(args.civilization_index_json))
    priority_ranked = _read_jsonl(Path(args.insight_priority_ranked_jsonl))
    flow_profile = _read_json(Path(args.insight_flow_profile_json))

    out = build_navigation(
        forecast=forecast,
        lattice=lattice,
        stabilizer=stabilizer,
        ci_data=ci_data,
        priority_ranked=priority_ranked,
        flow_profile=flow_profile,
    )

    p_nav = Path(args.output_navigation_json)
    p_nodes = Path(args.output_nodes_json)
    p_summary = Path(args.output_summary_json)
    p_nav.parent.mkdir(parents=True, exist_ok=True)
    p_nav.write_text(json.dumps(out["navigation"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_nodes.write_text(json.dumps(out["nodes"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(out["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_navigation_json={p_nav}")
    print(f"civilization_navigation_nodes_json={p_nodes}")
    print(f"civilization_navigation_summary_json={p_summary}")


if __name__ == "__main__":
    main()
