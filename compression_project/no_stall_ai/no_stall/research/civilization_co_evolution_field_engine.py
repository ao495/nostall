"""Civilization Co-Evolution Field Engine (65th line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _clip(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, value))


def _phase(attractor_strength: float) -> str:
    if attractor_strength < 0.35:
        return "field_emergent"
    if attractor_strength < 0.55:
        return "field_alignment"
    if attractor_strength < 0.75:
        return "field_attractor_formation"
    return "field_lock_in"


def build_output(
    clade_interaction_evolution: Dict[str, Any],
    co_evolution: Dict[str, Any],
    clade_specialization: Dict[str, Any],
    clade_adaptation: Dict[str, Any],
    environment_evolution: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    # primary channels
    evolution_drift = _clip(_safe_float(co_evolution.get("evolution_drift"), 0.0), 0.0, 1.0)
    co_evolution_coupling = _clip(_safe_float(co_evolution.get("co_evolution_coupling"), 0.0), 0.0, 1.0)
    dpv = co_evolution.get("dual_pressure_vector", {})
    if not isinstance(dpv, dict):
        dpv = {}
    civilization_pressure = _clip(_safe_float(dpv.get("civilization_pressure"), 0.0), 0.0, 1.0)
    mini_pressure = _clip(_safe_float(dpv.get("mini_pressure"), 0.0), 0.0, 1.0)
    dual_pressure = _clip(_safe_float(dpv.get("combined"), 0.0), 0.0, 1.0)

    pressure_channels = co_evolution.get("pressure_channels", {})
    if not isinstance(pressure_channels, dict):
        pressure_channels = {}
    adaptive_evolution_boost = _clip(_safe_float(pressure_channels.get("adaptive_evolution_boost"), 0.0), 0.0, 1.0)
    internal_adaptation_shift = _clip(_safe_float(pressure_channels.get("internal_adaptation_shift"), 0.0), 0.0, 1.0)
    environment_evolution_shift = _clip(_safe_float(pressure_channels.get("environment_evolution_shift"), 0.0), 0.0, 1.0)

    specialization_index = _clip(_safe_float(clade_specialization.get("specialization_index"), 0.0), 0.0, 1.0)
    specialization_axis_score = clade_specialization.get("specialization_axis_score", {})
    if not isinstance(specialization_axis_score, dict):
        specialization_axis_score = {}
    resource_concentration = _clip(
        _safe_float(specialization_axis_score.get("resource_concentration"), 0.0), 0.0, 1.0
    )

    interaction_source = clade_interaction_evolution.get("source", {})
    if not isinstance(interaction_source, dict):
        interaction_source = {}
    hybridization_potential = _clip(_safe_float(interaction_source.get("hybridization_potential"), 0.0), 0.0, 1.0)
    cooperation_gain = _clip(_safe_float(interaction_source.get("cooperation_gain"), 0.0), 0.0, 1.0)

    # core metrics
    field_stability = _clip(
        0.25 * (1.0 - evolution_drift)
        + 0.25 * co_evolution_coupling
        + 0.20 * internal_adaptation_shift
        + 0.15 * environment_evolution_shift
        + 0.15 * specialization_index
    )
    attractor_strength = _clip(
        0.30 * specialization_index
        + 0.25 * co_evolution_coupling
        + 0.25 * (1.0 - evolution_drift)
        + 0.20 * adaptive_evolution_boost
    )

    field_vector = {
        "resource_axis": _clip(0.25 * resource_concentration + 0.25 * civilization_pressure),
        "exploration_axis": _clip(0.20 * mini_pressure + 0.20 * dual_pressure),
        "stability_axis": _clip(0.25 * (1.0 - evolution_drift) + 0.10 * internal_adaptation_shift),
        "diversification_axis": _clip(0.20 * hybridization_potential + 0.20 * cooperation_gain),
    }

    phase = _phase(attractor_strength)
    top_action = "reinforce_field_alignment"
    if phase == "field_attractor_formation":
        if field_vector["diversification_axis"] >= field_vector["stability_axis"]:
            top_action = "diversify_exploration_paths"
        else:
            top_action = "amplify_attractor_core"
    elif phase == "field_lock_in":
        top_action = "reduce_drift_variance"
    elif phase == "field_alignment":
        if field_stability < 0.5:
            top_action = "increase_stability_bias"

    actions = [
        {"action": top_action, "strength": round(attractor_strength, 4), "reason": phase},
        {
            "action": "increase_stability_bias" if field_stability < 0.5 else "preserve_field_stability",
            "strength": round(field_stability, 4),
            "reason": "field_stability",
        },
    ]

    output = {
        "timestamp": ts,
        "co_evolution_field_phase": phase,
        "field_stability": round(field_stability, 4),
        "attractor_strength": round(attractor_strength, 4),
        "field_vector": {k: round(v, 4) for k, v in field_vector.items()},
        "source": {
            "co_evolution_coupling": round(co_evolution_coupling, 4),
            "evolution_drift": round(evolution_drift, 4),
            "specialization_index": round(specialization_index, 4),
            "adaptive_evolution_boost": round(adaptive_evolution_boost, 4),
            "internal_adaptation_shift": round(internal_adaptation_shift, 4),
            "environment_evolution_shift": round(environment_evolution_shift, 4),
            "civilization_pressure": round(civilization_pressure, 4),
            "mini_pressure": round(mini_pressure, 4),
            "dual_pressure_vector": round(dual_pressure, 4),
        },
        "actions": actions,
        "top_action": top_action,
    }

    summary = {
        "co_evolution_field_phase": output["co_evolution_field_phase"],
        "field_stability": output["field_stability"],
        "attractor_strength": output["attractor_strength"],
        "field_vector_top_axis": max(output["field_vector"], key=output["field_vector"].get),
        "top_action": top_action,
    }
    history = {
        "timestamp": ts,
        "field_stability": output["field_stability"],
        "attractor_strength": output["attractor_strength"],
        "evolution_drift": round(evolution_drift, 4),
        "co_evolution_coupling": round(co_evolution_coupling, 4),
        "co_evolution_field_phase": output["co_evolution_field_phase"],
        "top_action": top_action,
    }

    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Co-Evolution Field Engine.")
    parser.add_argument(
        "--clade-interaction-evolution-json",
        default="no_stall/research/civilization_clade_interaction_evolution.json",
    )
    parser.add_argument("--co-evolution-json", default="no_stall/research/civilization_co_evolution.json")
    parser.add_argument("--clade-specialization-json", default="no_stall/research/civilization_clade_specialization.json")
    parser.add_argument("--clade-adaptation-json", default="no_stall/research/civilization_clade_adaptation.json")
    parser.add_argument("--environment-evolution-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_co_evolution_field.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_co_evolution_field_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_co_evolution_field_history.jsonl")
    args = parser.parse_args()

    rows = build_output(
        clade_interaction_evolution=_read_json(Path(args.clade_interaction_evolution_json)),
        co_evolution=_read_json(Path(args.co_evolution_json)),
        clade_specialization=_read_json(Path(args.clade_specialization_json)),
        clade_adaptation=_read_json(Path(args.clade_adaptation_json)),
        environment_evolution=_read_json(Path(args.environment_evolution_json)),
        internal_adaptation=_read_json(Path(args.internal_adaptation_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_co_evolution_field_json={p_out}")
    print(f"civilization_co_evolution_field_summary_json={p_summary}")
    print(f"civilization_co_evolution_field_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()

