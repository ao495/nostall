"""Civilization <-> Mini <-> Darwin multi-feedback processor (50th line)."""

from __future__ import annotations

import argparse
import json
import math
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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _mini_action_effectiveness(mini_adapter: Dict[str, Any]) -> float:
    return _clip(
        0.4 * _safe_float(mini_adapter.get("mini_xp_gain"), 0.0)
        + 0.3 * _safe_float(mini_adapter.get("mini_evolution_bias"), 0.0)
        + 0.3 * _safe_float(mini_adapter.get("civilization_influence_strength"), 0.0),
        0.0,
        1.0,
    )


def _darwin_metrics(darwin_source: Dict[str, Any], mini_adapter: Dict[str, Any]) -> Dict[str, float]:
    survival = _clip(
        _safe_float(darwin_source.get("survival_rate"), _safe_float(mini_adapter.get("darwin_bias", {}).get("survival_bonus"), 0.5)),
        0.0,
        1.0,
    )
    mutation = _clip(
        _safe_float(darwin_source.get("mutation_pressure"), _safe_float(mini_adapter.get("darwin_bias", {}).get("mutation_pressure"), 0.4)),
        0.0,
        1.0,
    )
    diversity = _clip(_safe_float(darwin_source.get("diversity_index"), 0.5), 0.0, 1.0)
    drift_change = _clip(_safe_float(darwin_source.get("drift_delta"), _safe_float(mini_adapter.get("mini_drift_control"), 0.0)), -1.0, 1.0)
    return {
        "survival_rate": round(survival, 4),
        "mutation_pressure": round(mutation, 4),
        "diversity_index": round(diversity, 4),
        "drift_delta": round(drift_change, 4),
    }


def build_multifeedback(
    structural_field: Dict[str, Any],
    behavioral: Dict[str, Any],
    feedback: Dict[str, Any],
    mini_adapter: Dict[str, Any],
    darwin_source: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    field_strength = _clip(_safe_float(structural_field.get("field_strength"), 0.0), 0.0, 1.0)
    field_phase = str(structural_field.get("field_phase", "Collapse"))
    behavior_strength = _clip(_safe_float(behavioral.get("behavior_strength"), 0.0), 0.0, 1.0)
    feedback_confidence = _clip(_safe_float(feedback.get("feedback_metrics", {}).get("feedback_confidence"), 0.0), 0.0, 1.0)
    expected_ci_shift = _clip(_safe_float(feedback.get("feedback_metrics", {}).get("expected_ci_shift"), 0.0), 0.0, 1.0)

    mini_effectiveness = _mini_action_effectiveness(mini_adapter)
    mini_coherence = _clip(
        0.45 * _safe_float(mini_adapter.get("civilization_influence_strength"), 0.0)
        + 0.30 * mini_effectiveness
        + 0.25 * _clip(1.0 - abs(_safe_float(mini_adapter.get("mini_drift_control"), 0.0)), 0.0, 1.0),
        0.0,
        1.0,
    )

    d = _darwin_metrics(darwin_source, mini_adapter)
    darwin_adaptive_pressure = _clip(
        0.45 * d["mutation_pressure"]
        + 0.35 * (1.0 - d["survival_rate"])
        + 0.20 * abs(d["drift_delta"]),
        0.0,
        1.0,
    )

    # Multi-feedback tensor (3x3):
    # rows: Civ, Mini, Darwin ; cols: influence to Civ/Mini/Darwin
    tensor = {
        "civ_to_civ": round(_clip(0.4 * feedback_confidence + 0.3 * behavior_strength + 0.3 * (1.0 - field_strength), 0.0, 1.0), 4),
        "civ_to_mini": round(_clip(_safe_float(mini_adapter.get("civilization_influence_strength"), 0.0), 0.0, 1.0), 4),
        "civ_to_darwin": round(_clip(0.5 * expected_ci_shift + 0.5 * _safe_float(mini_adapter.get("mini_evolution_bias"), 0.0), 0.0, 1.0), 4),
        "mini_to_civ": round(mini_coherence, 4),
        "mini_to_mini": round(_clip(mini_effectiveness, 0.0, 1.0), 4),
        "mini_to_darwin": round(_clip(0.6 * _safe_float(mini_adapter.get("mini_evolution_bias"), 0.0) + 0.4 * mini_effectiveness, 0.0, 1.0), 4),
        "darwin_to_civ": round(_clip(0.5 * d["survival_rate"] + 0.5 * d["diversity_index"], 0.0, 1.0), 4),
        "darwin_to_mini": round(_clip(0.5 * (1.0 - d["mutation_pressure"]) + 0.5 * d["survival_rate"], 0.0, 1.0), 4),
        "darwin_to_darwin": round(_clip(0.5 * d["diversity_index"] + 0.5 * (1.0 - abs(d["drift_delta"])), 0.0, 1.0), 4),
    }

    eci = _clip(
        0.30 * tensor["civ_to_mini"]
        + 0.25 * tensor["mini_to_civ"]
        + 0.20 * tensor["darwin_to_civ"]
        + 0.15 * tensor["mini_to_darwin"]
        + 0.10 * tensor["civ_to_darwin"],
        0.0,
        1.0,
    )
    cycle_stability = _clip(
        0.35 * feedback_confidence
        + 0.25 * mini_coherence
        + 0.20 * (1.0 - darwin_adaptive_pressure)
        + 0.20 * _clip(1.0 - abs(_safe_float(mini_adapter.get("mini_drift_control"), 0.0)), 0.0, 1.0),
        0.0,
        1.0,
    )

    civilization_influence_delta = {
        "coherence": round(_clip(0.5 * mini_coherence + 0.5 * tensor["darwin_to_civ"] - 0.2, -1.0, 1.0), 4),
        "evolution_velocity": round(_clip(0.5 * eci + 0.3 * expected_ci_shift - 0.2 * darwin_adaptive_pressure, -1.0, 1.0), 4),
        "ci": round(_clip(0.6 * expected_ci_shift + 0.2 * mini_effectiveness + 0.2 * tensor["darwin_to_civ"] - 0.2, -1.0, 1.0), 4),
        "entropy": round(_clip(0.4 * darwin_adaptive_pressure - 0.3 * feedback_confidence - 0.2, -1.0, 1.0), 4),
    }

    actions = []
    if cycle_stability < 0.45:
        actions = [
            {"action": "tighten_feedback_coupling", "strength": round(_clip(1.0 - cycle_stability, 0.0, 1.0), 4)},
            {"action": "reduce_mutation_pressure", "strength": round(_clip(darwin_adaptive_pressure, 0.0, 1.0), 4)},
        ]
    elif eci > 0.65:
        actions = [
            {"action": "amplify_cross_layer_learning", "strength": round(_clip(eci, 0.0, 1.0), 4)},
            {"action": "expand_mini_ecosystem_window", "strength": round(_clip(mini_coherence, 0.0, 1.0), 4)},
        ]
    else:
        actions = [
            {"action": "maintain_balanced_feedback", "strength": round(_clip(cycle_stability, 0.0, 1.0), 4)},
            {"action": "monitor_darwin_variance", "strength": round(_clip(darwin_adaptive_pressure, 0.0, 1.0), 4)},
        ]

    output = {
        "timestamp": ts,
        "field_phase": field_phase,
        "mini_metrics": {
            "mini_action_effectiveness": round(mini_effectiveness, 4),
            "mini_coherence_score": round(mini_coherence, 4),
            "mini_count": int(_safe_float(mini_adapter.get("mini_count"), 0)),
        },
        "darwin_metrics": d,
        "darwin_adaptive_pressure": round(darwin_adaptive_pressure, 4),
        "multifeedback_tensor": tensor,
        "civilization_influence_delta": civilization_influence_delta,
        "evolution_coupling_index": round(eci, 4),
        "cycle_stability_score": round(cycle_stability, 4),
        "actions": actions,
    }
    summary = {
        "field_phase": field_phase,
        "evolution_coupling_index": output["evolution_coupling_index"],
        "cycle_stability_score": output["cycle_stability_score"],
        "darwin_adaptive_pressure": output["darwin_adaptive_pressure"],
        "mini_coherence_score": output["mini_metrics"]["mini_coherence_score"],
        "top_action": actions[0]["action"] if actions else "",
    }
    history_row = {
        "timestamp": ts,
        "evolution_coupling_index": output["evolution_coupling_index"],
        "cycle_stability_score": output["cycle_stability_score"],
        "darwin_adaptive_pressure": output["darwin_adaptive_pressure"],
        "mini_coherence_score": output["mini_metrics"]["mini_coherence_score"],
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization <-> Mini <-> Darwin multi-feedback processor.")
    parser.add_argument("--civilization-structural-field-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--civilization-behavioral-dynamics-json", default="no_stall/research/civilization_behavioral_dynamics.json")
    parser.add_argument("--civilization-behavior-evolution-feedback-json", default="no_stall/research/civilization_behavior_evolution_feedback.json")
    parser.add_argument("--civilization-mini-adapter-json", default="no_stall/research/civilization_mini_adapter.json")
    parser.add_argument("--darwin-source-json", default="no_stall/research/darwin_feedback_state.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_multifeedback.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_multifeedback_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_multifeedback_history.jsonl")
    args = parser.parse_args()

    rows = build_multifeedback(
        structural_field=_read_json(Path(args.civilization_structural_field_json)),
        behavioral=_read_json(Path(args.civilization_behavioral_dynamics_json)),
        feedback=_read_json(Path(args.civilization_behavior_evolution_feedback_json)),
        mini_adapter=_read_json(Path(args.civilization_mini_adapter_json)),
        darwin_source=_read_json(Path(args.darwin_source_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_multifeedback_json={p_out}")
    print(f"civilization_multifeedback_summary_json={p_summary}")
    print(f"civilization_multifeedback_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
