"""Civilization Field Consolidation Engine (66th line)."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


AXES = ["resource_axis", "exploration_axis", "stability_axis", "diversification_axis"]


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


def _normalize(vec: Dict[str, float]) -> Dict[str, float]:
    raw = {k: _clip(_safe_float(v), 0.0, 1.0) for k, v in vec.items()}
    s = sum(raw.values())
    if s <= 0:
        return {k: round(1.0 / len(raw), 4) for k in raw}
    return {k: round(v / s, 4) for k, v in raw.items()}


def _phase(fci: float) -> str:
    if fci < 0.35:
        return "consolidation_bootstrap"
    if fci < 0.5:
        return "field_purification"
    if fci < 0.7:
        return "axis_merging"
    return "stable_consolidation"


def build_output(
    co_evolution_field: Dict[str, Any],
    co_evolution: Dict[str, Any],
    clade_interaction_evolution: Dict[str, Any],
    clade_specialization: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    field_stability = _clip(_safe_float(co_evolution_field.get("field_stability"), 0.0), 0.0, 1.0)
    attractor_strength = _clip(_safe_float(co_evolution_field.get("attractor_strength"), 0.0), 0.0, 1.0)
    evolution_drift = _clip(_safe_float(co_evolution.get("evolution_drift"), 0.0), 0.0, 1.0)
    specialization_index = _clip(_safe_float(clade_specialization.get("specialization_index"), 0.0), 0.0, 1.0)
    internal_adaptation_index = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.0), 0.0, 1.0)

    interaction_channels = clade_interaction_evolution.get("pressure_channels", {})
    if not isinstance(interaction_channels, dict):
        interaction_channels = {}
    internal_adaptation_shift = _clip(_safe_float(interaction_channels.get("internal_adaptation_shift"), 0.0), 0.0, 1.0)

    fci = _clip(
        0.35 * field_stability
        + 0.25 * attractor_strength
        + 0.15 * internal_adaptation_index
        + 0.15 * specialization_index
        + 0.10 * (1.0 - evolution_drift)
    )

    consolidation_gain = _clip(
        0.4 * field_stability + 0.3 * attractor_strength + 0.3 * (1.0 - evolution_drift)
    )

    # unified vector
    fv = co_evolution_field.get("field_vector", {})
    if not isinstance(fv, dict):
        fv = {}
    field_vector = {k: _clip(_safe_float(fv.get(k), 0.0), 0.0, 1.0) for k in AXES}

    sas = clade_specialization.get("specialization_axis_score", {})
    if not isinstance(sas, dict):
        sas = {}
    specialization_axis_vector = {
        "resource_axis": _clip(_safe_float(sas.get("resource_concentration"), 0.0), 0.0, 1.0),
        "exploration_axis": _clip(_safe_float(sas.get("exploration_drive"), 0.0), 0.0, 1.0),
        "stability_axis": _clip(_safe_float(sas.get("defensive_coherence"), 0.0), 0.0, 1.0),
        "diversification_axis": _clip(_safe_float(sas.get("mutation_openness"), 0.0), 0.0, 1.0),
    }

    ism = internal_adaptation.get("internal_stability_map", {})
    if not isinstance(ism, dict):
        ism = {}
    isv = internal_adaptation.get("internal_shift_vector", {})
    if not isinstance(isv, dict):
        isv = {}
    bva = internal_adaptation.get("behavior_vector_after", {})
    if not isinstance(bva, dict):
        bva = {}
    adaptation_axis_vector = {
        "resource_axis": _clip(abs(_safe_float(isv.get("density_shift"), 0.0)) + 0.2 * _safe_float(ism.get("coherence_after"), 0.0), 0.0, 1.0),
        "exploration_axis": _clip(abs(_safe_float(bva.get("signal"), 0.0)), 0.0, 1.0),
        "stability_axis": _clip(_safe_float(ism.get("coherence_after"), 0.0), 0.0, 1.0),
        "diversification_axis": _clip(abs(_safe_float(isv.get("potential_shift"), 0.0)), 0.0, 1.0),
    }

    unified_raw = {
        axis: 0.5 * field_vector.get(axis, 0.0)
        + 0.25 * specialization_axis_vector.get(axis, 0.0)
        + 0.25 * adaptation_axis_vector.get(axis, 0.0)
        for axis in AXES
    }
    unified_vector = _normalize(unified_raw)

    field_noise_ratio = _clip(1.0 - consolidation_gain, 0.0, 1.0)
    axis_merge_ratio = max(unified_vector.values()) if unified_vector else 0.0
    phase = _phase(fci)

    action_map = {
        "consolidation_bootstrap": "reinforce_unified_field",
        "field_purification": "eliminate_field_noise",
        "axis_merging": "merge_minor_axes",
        "stable_consolidation": "stabilize_field_structure",
    }
    top_action = action_map[phase]
    if phase == "axis_merging" and unified_vector.get("diversification_axis", 0.0) >= unified_vector.get("stability_axis", 0.0):
        top_action = "expand_field_influence"
    elif field_noise_ratio > 0.45:
        top_action = "adjust_drift_tolerance"

    output = {
        "timestamp": ts,
        "field_consolidation_phase": phase,
        "field_consolidation_index": round(fci, 4),
        "consolidation_gain": round(consolidation_gain, 4),
        "field_noise_ratio": round(field_noise_ratio, 4),
        "axis_merge_ratio": round(axis_merge_ratio, 4),
        "unified_field_vector": unified_vector,
        "source": {
            "field_stability": round(field_stability, 4),
            "attractor_strength": round(attractor_strength, 4),
            "evolution_drift": round(evolution_drift, 4),
            "specialization_index": round(specialization_index, 4),
            "internal_adaptation_index": round(internal_adaptation_index, 4),
            "internal_adaptation_shift": round(internal_adaptation_shift, 4),
        },
        "actions": [
            {"action": top_action, "strength": round(fci, 4), "reason": phase},
            {
                "action": "inject_divergence_stabilizers" if unified_vector.get("diversification_axis", 0.0) > 0.3 else "propagate_field_vector",
                "strength": round(unified_vector.get("diversification_axis", 0.0), 4),
                "reason": "diversification_control",
            },
        ],
        "top_action": top_action,
    }

    summary = {
        "field_consolidation_phase": output["field_consolidation_phase"],
        "field_consolidation_index": output["field_consolidation_index"],
        "consolidation_gain": output["consolidation_gain"],
        "field_vector_top_axis": max(unified_vector, key=unified_vector.get),
        "field_noise_ratio": output["field_noise_ratio"],
        "axis_merge_ratio": output["axis_merge_ratio"],
        "top_action": top_action,
    }
    history = {
        "timestamp": ts,
        "field_consolidation_index": output["field_consolidation_index"],
        "consolidation_gain": output["consolidation_gain"],
        "field_noise_ratio": output["field_noise_ratio"],
        "axis_merge_ratio": output["axis_merge_ratio"],
        "evolution_drift": round(evolution_drift, 4),
        "field_consolidation_phase": output["field_consolidation_phase"],
        "top_action": top_action,
    }
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Field Consolidation Engine.")
    parser.add_argument("--co-evolution-field-json", default="no_stall/research/civilization_co_evolution_field.json")
    parser.add_argument("--co-evolution-json", default="no_stall/research/civilization_co_evolution.json")
    parser.add_argument("--clade-interaction-evolution-json", default="no_stall/research/civilization_clade_interaction_evolution.json")
    parser.add_argument("--clade-specialization-json", default="no_stall/research/civilization_clade_specialization.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_field_consolidation.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_field_consolidation_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_field_consolidation_history.jsonl")
    args = parser.parse_args()

    rows = build_output(
        co_evolution_field=_read_json(Path(args.co_evolution_field_json)),
        co_evolution=_read_json(Path(args.co_evolution_json)),
        clade_interaction_evolution=_read_json(Path(args.clade_interaction_evolution_json)),
        clade_specialization=_read_json(Path(args.clade_specialization_json)),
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

    print(f"civilization_field_consolidation_json={p_out}")
    print(f"civilization_field_consolidation_summary_json={p_summary}")
    print(f"civilization_field_consolidation_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
