"""Civilization Tri-Overlayer Integration Engine (67th line)."""

from __future__ import annotations

import argparse
import json
import math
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


def _norm(vec: Dict[str, float]) -> float:
    vals = [float(vec.get(k, 0.0)) for k in vec]
    if not vals:
        return 0.0
    n = math.sqrt(sum(v * v for v in vals))
    return _clip(n / math.sqrt(len(vals)), 0.0, 1.0)


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _phase(index_value: float) -> str:
    if index_value < 0.25:
        return "weak_coupling"
    if index_value < 0.45:
        return "moderate_coupling"
    if index_value < 0.65:
        return "strong_coupling"
    return "over_coupling"


def build_output(
    field_consolidation: Dict[str, Any],
    co_evolution_field: Dict[str, Any],
    co_evolution: Dict[str, Any],
    clade_specialization: Dict[str, Any],
    clade_interaction_evolution: Dict[str, Any],
    mini_darwin_adaptive: Dict[str, Any],
    internal_adaptation: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    # Unified Field Extraction
    consolidated_vec = field_consolidation.get("unified_field_vector", {})
    if not isinstance(consolidated_vec, dict):
        consolidated_vec = {}
    coevo_field_vec = co_evolution_field.get("field_vector", {})
    if not isinstance(coevo_field_vec, dict):
        coevo_field_vec = {}

    ie_vec_raw = clade_interaction_evolution.get("clade_role_rebalance_vector", {})
    if not isinstance(ie_vec_raw, dict):
        ie_vec_raw = {}
    agg = ie_vec_raw.get("aggregate_vector", {})
    if not isinstance(agg, dict):
        agg = {}
    interaction_vec = {
        "resource_axis": _safe_float(agg.get("resource_concentration"), 0.0),
        "exploration_axis": _safe_float(agg.get("exploration_drive"), 0.0),
        "stability_axis": _safe_float(agg.get("defensive_coherence"), 0.0),
        "diversification_axis": _safe_float(agg.get("mutation_openness"), 0.0),
    }

    w1, w2, w3 = 0.45, 0.35, 0.20
    uf_raw = {
        axis: w1 * _safe_float(consolidated_vec.get(axis), 0.0)
        + w2 * _safe_float(coevo_field_vec.get(axis), 0.0)
        + w3 * _safe_float(interaction_vec.get(axis), 0.0)
        for axis in AXES
    }
    unified_field = _normalize(uf_raw)

    # Civilization overlayer projection
    sas = clade_specialization.get("specialization_axis_score", {})
    if not isinstance(sas, dict):
        sas = {}
    civ_axis_matrix = {
        "resource_axis": _clip(_safe_float(sas.get("resource_concentration"), 0.25), 0.0, 1.0),
        "exploration_axis": _clip(_safe_float(sas.get("exploration_drive"), 0.25), 0.0, 1.0),
        "stability_axis": _clip(_safe_float(sas.get("defensive_coherence"), 0.25), 0.0, 1.0),
        "diversification_axis": _clip(_safe_float(sas.get("mutation_openness"), 0.25), 0.0, 1.0),
    }
    policy_shift_vector = {axis: _clip(unified_field[axis] * civ_axis_matrix[axis], 0.0, 1.0) for axis in AXES}
    specialization_index = _clip(_safe_float(clade_specialization.get("specialization_index"), 0.0), 0.0, 1.0)
    policy_shift_norm = _norm(policy_shift_vector)
    specialization_bias = _clip(0.7 * policy_shift_norm + 0.3 * specialization_index, 0.0, 1.0)
    internal_adaptation_index = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.0), 0.0, 1.0)
    adaptation_level_shift = _clip(_sigmoid((policy_shift_norm + internal_adaptation_index) - 0.85), 0.0, 1.0)

    # Mini overlayer projection
    mini_adapt = mini_darwin_adaptive.get("mini_adaptation", {})
    if not isinstance(mini_adapt, dict):
        mini_adapt = {}
    mini_sensitivity = _clip(_safe_float(mini_adapt.get("action_flexibility"), 0.5), 0.0, 1.0)
    mini_behavior_bias = {axis: _clip(unified_field[axis] * mini_sensitivity, 0.0, 1.0) for axis in AXES}
    mean_uf = sum(unified_field.values()) / len(AXES)
    mini_drift_control = {axis: round(_clip(-(unified_field[axis] - mean_uf), -1.0, 1.0), 4) for axis in AXES}
    uf_norm = _norm(unified_field)
    xp_scale = _clip(_safe_float(mini_adapt.get("xp_multiplier"), 0.8), 0.0, 2.0)
    mini_xp_gain = round(_clip(uf_norm * xp_scale, 0.0, 1.5), 4)
    darwin_adapt = mini_darwin_adaptive.get("darwin_adaptation", {})
    if not isinstance(darwin_adapt, dict):
        darwin_adapt = {}
    mini_mutation_bias = round(
        _clip(_safe_float(darwin_adapt.get("mutation_range"), 0.5) * unified_field["diversification_axis"], 0.0, 1.0),
        4,
    )

    # Darwin overlayer projection
    pressure_scale = _clip(_safe_float(darwin_adapt.get("selection_pressure"), 1.0), 0.0, 2.0)
    darwin_selection_pressure = round(_clip(uf_norm * pressure_scale, 0.0, 2.0), 4)
    darwin_mutation_focus = {axis: round(abs(unified_field[axis]), 4) for axis in AXES}
    field_noise = _clip(_safe_float(field_consolidation.get("field_noise_ratio"), 0.5), 0.0, 1.0)
    darwin_survival_bias = round(_clip(math.exp(-field_noise), 0.0, 1.0), 4)

    # Tri coupling
    mini_bias_norm = _norm(mini_behavior_bias)
    darwin_pressure_norm = _clip(darwin_selection_pressure / 2.0, 0.0, 1.0)
    tri_coupling_index = round(
        _clip(
            0.35 * policy_shift_norm
            + 0.35 * mini_bias_norm
            + 0.30 * darwin_pressure_norm
        ),
        4,
    )
    phase = _phase(tri_coupling_index)

    action_map = {
        "weak_coupling": "reinforce_field_alignment",
        "moderate_coupling": "boost_civilization_specialization",
        "strong_coupling": "accelerate_mini_learning",
        "over_coupling": "rebalance_tri_layer_coupling",
    }
    top_action = action_map[phase]
    if phase in {"moderate_coupling", "strong_coupling"} and darwin_pressure_norm > 0.6:
        top_action = "shape_darwin_pressure"

    output = {
        "timestamp": ts,
        "tri_overlayer_phase": phase,
        "tri_coupling_index": tri_coupling_index,
        "unified_field": unified_field,
        "civilization_projection": {
            "policy_shift_vector": {k: round(v, 4) for k, v in policy_shift_vector.items()},
            "specialization_bias": round(specialization_bias, 4),
            "adaptation_level_shift": round(adaptation_level_shift, 4),
        },
        "mini_projection": {
            "mini_behavior_bias": {k: round(v, 4) for k, v in mini_behavior_bias.items()},
            "mini_drift_control": mini_drift_control,
            "mini_xp_gain": mini_xp_gain,
            "mini_mutation_bias": mini_mutation_bias,
        },
        "darwin_projection": {
            "darwin_selection_pressure": darwin_selection_pressure,
            "darwin_mutation_focus": darwin_mutation_focus,
            "darwin_survival_bias": darwin_survival_bias,
        },
        "actions": [
            {"action": top_action, "strength": tri_coupling_index, "reason": phase},
            {
                "action": "rebalance_tri_layer_coupling" if tri_coupling_index > 0.65 else "couple_layers_incrementally",
                "strength": round(abs(policy_shift_norm - mini_bias_norm), 4),
                "reason": "layer_balance",
            },
        ],
        "top_action": top_action,
    }

    summary = {
        "tri_overlayer_phase": phase,
        "tri_coupling_index": tri_coupling_index,
        "field_norm": round(uf_norm, 4),
        "specialization_shift": round(specialization_bias, 4),
        "mini_learning_bias": round(mini_bias_norm, 4),
        "darwin_pressure_norm": round(darwin_pressure_norm, 4),
        "top_action": top_action,
    }
    history = {
        "timestamp": ts,
        **summary,
    }
    return {"output": output, "summary": summary, "history": history}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Tri-Overlayer Integration Engine.")
    parser.add_argument("--field-consolidation-json", default="no_stall/research/civilization_field_consolidation.json")
    parser.add_argument("--co-evolution-field-json", default="no_stall/research/civilization_co_evolution_field.json")
    parser.add_argument("--co-evolution-json", default="no_stall/research/civilization_co_evolution.json")
    parser.add_argument("--clade-specialization-json", default="no_stall/research/civilization_clade_specialization.json")
    parser.add_argument("--clade-interaction-evolution-json", default="no_stall/research/civilization_clade_interaction_evolution.json")
    parser.add_argument("--mini-darwin-adaptive-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_tri_overlayer_integration.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_tri_overlayer_integration_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_tri_overlayer_integration_history.jsonl")
    args = parser.parse_args()

    rows = build_output(
        field_consolidation=_read_json(Path(args.field_consolidation_json)),
        co_evolution_field=_read_json(Path(args.co_evolution_field_json)),
        co_evolution=_read_json(Path(args.co_evolution_json)),
        clade_specialization=_read_json(Path(args.clade_specialization_json)),
        clade_interaction_evolution=_read_json(Path(args.clade_interaction_evolution_json)),
        mini_darwin_adaptive=_read_json(Path(args.mini_darwin_adaptive_json)),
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

    print(f"civilization_tri_overlayer_integration_json={p_out}")
    print(f"civilization_tri_overlayer_integration_summary_json={p_summary}")
    print(f"civilization_tri_overlayer_integration_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()

