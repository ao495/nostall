"""Civilization External Constraints Engine (53rd line)."""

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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _default_constraints() -> Dict[str, float]:
    return {
        "physical": 0.42,
        "resource": 0.58,
        "communication": 0.47,
        "cognitive": 0.39,
        "social": 0.36,
        "noise": 0.31,
    }


def _resolve_constraints(config: Dict[str, Any]) -> Dict[str, float]:
    base = _default_constraints()
    if not isinstance(config, dict):
        return base
    for k in list(base.keys()):
        if k in config:
            base[k] = _clip(_safe_float(config.get(k), base[k]), 0.0, 1.0)
    return base


def _row_impacts(coeff: float, c: Dict[str, float]) -> Dict[str, float]:
    return {k: round(_clip(coeff * v, 0.0, 1.0), 4) for k, v in c.items()}


def build_external_constraints(
    parallel_core: Dict[str, Any],
    diversity_core: Dict[str, Any],
    multifeedback: Dict[str, Any],
    mini_adapter: Dict[str, Any],
    constraints_cfg: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()
    constraints = _resolve_constraints(constraints_cfg)

    divergence = _clip(_safe_float(diversity_core.get("divergence_score"), _safe_float(parallel_core.get("civilization_divergence_score"), 0.0)), 0.0, 1.0)
    interaction = _clip(_safe_float(diversity_core.get("interaction_strength"), _safe_float(parallel_core.get("interaction_strength"), 0.0)), 0.0, 1.0)
    coherence = _clip(_safe_float(diversity_core.get("coherence_index"), 0.5), 0.0, 1.0)
    diversity = _clip(_safe_float(diversity_core.get("diversity_index"), 0.0), 0.0, 1.0)
    eci = _clip(_safe_float(multifeedback.get("evolution_coupling_index"), 0.5), 0.0, 1.0)
    mini_influence = _clip(_safe_float(mini_adapter.get("civilization_influence_strength"), 0.5), 0.0, 1.0)

    # Global constraint pressure combines environment intensity + current convergence state.
    constraints_mean = sum(constraints.values()) / max(1, len(constraints))
    constraint_pressure = _clip(
        0.45 * constraints_mean
        + 0.25 * interaction
        + 0.20 * (1.0 - diversity)
        + 0.10 * (1.0 - divergence),
        0.0,
        1.0,
    )
    constraint_resilience = _clip(
        0.35 * coherence
        + 0.30 * eci
        + 0.20 * mini_influence
        + 0.15 * diversity,
        0.0,
        1.0,
    )

    # External Constraint Tensor (ECT): rows civ/mini/darwin -> columns constraint classes.
    civ_coeff = _clip(0.65 + 0.20 * constraint_pressure, 0.0, 1.0)
    mini_coeff = _clip(0.55 + 0.30 * mini_influence, 0.0, 1.0)
    darwin_coeff = _clip(0.60 + 0.25 * (1.0 - diversity), 0.0, 1.0)
    ect = {
        "columns": ["physical", "resource", "communication", "cognitive", "social", "noise"],
        "civ": _row_impacts(civ_coeff, constraints),
        "mini": _row_impacts(mini_coeff, constraints),
        "darwin": _row_impacts(darwin_coeff, constraints),
    }

    adaptive_constraint_index = _clip(
        0.50 * constraint_resilience + 0.50 * (1.0 - constraint_pressure),
        0.0,
        1.0,
    )

    civilization_projection = {
        "coherence_delta": round(_clip(-0.18 * constraint_pressure + 0.12 * constraint_resilience, -1.0, 1.0), 4),
        "evolution_velocity_delta": round(_clip(-0.12 * constraints["resource"] + 0.14 * diversity, -1.0, 1.0), 4),
        "entropy_delta": round(_clip(0.20 * constraints["noise"] + 0.08 * constraints["communication"] - 0.10 * coherence, -1.0, 1.0), 4),
    }
    mini_projection = {
        "xp_gain_modifier": round(_clip(1.0 - 0.25 * constraints["resource"] - 0.10 * constraints["social"], 0.5, 1.2), 4),
        "drift_modifier": round(_clip(0.20 * constraints["physical"] - 0.15 * coherence, -1.0, 1.0), 4),
        "action_flexibility": round(_clip(1.0 - 0.30 * constraints["communication"], 0.4, 1.2), 4),
    }
    darwin_projection = {
        "mutation_range_modifier": round(_clip(1.0 - 0.22 * constraints["physical"] + 0.25 * constraints["noise"], 0.5, 1.5), 4),
        "selection_pressure_modifier": round(_clip(1.0 + 0.30 * constraints["resource"] + 0.15 * constraints["social"], 0.8, 1.6), 4),
        "survival_bias_modifier": round(_clip(1.0 - 0.20 * constraints["resource"] + 0.12 * coherence, 0.6, 1.4), 4),
    }

    actions: List[Dict[str, Any]] = []
    if constraint_pressure > 0.70:
        actions = [
            {"action": "reduce_resource_load", "strength": round(constraint_pressure, 4), "reason": "high_constraint_pressure"},
            {"action": "increase_communication_buffer", "strength": round(constraints["communication"], 4), "reason": "latency_risk"},
        ]
    elif adaptive_constraint_index < 0.45:
        actions = [
            {"action": "boost_resilience_training", "strength": round(1.0 - adaptive_constraint_index, 4), "reason": "low_adaptive_index"},
            {"action": "limit_mutation_spread", "strength": round(constraints["noise"], 4), "reason": "stability_recovery"},
        ]
    else:
        actions = [
            {"action": "maintain_balanced_constraints", "strength": round(adaptive_constraint_index, 4), "reason": "stable_external_field"}
        ]

    output = {
        "timestamp": ts,
        "constraint_phase": "high_pressure" if constraint_pressure > 0.70 else ("adaptive" if adaptive_constraint_index < 0.45 else "balanced"),
        "constraint_profile": constraints,
        "constraint_pressure": round(constraint_pressure, 4),
        "constraint_resilience": round(constraint_resilience, 4),
        "adaptive_constraint_index": round(adaptive_constraint_index, 4),
        "external_constraint_tensor": ect,
        "civilization_projection": civilization_projection,
        "mini_projection": mini_projection,
        "darwin_projection": darwin_projection,
        "actions": actions,
    }
    summary = {
        "constraint_phase": output["constraint_phase"],
        "constraint_pressure": output["constraint_pressure"],
        "constraint_resilience": output["constraint_resilience"],
        "adaptive_constraint_index": output["adaptive_constraint_index"],
        "top_action": actions[0]["action"] if actions else "",
    }
    history_row = {
        "timestamp": ts,
        "constraint_phase": output["constraint_phase"],
        "constraint_pressure": output["constraint_pressure"],
        "constraint_resilience": output["constraint_resilience"],
        "adaptive_constraint_index": output["adaptive_constraint_index"],
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization External Constraints Engine.")
    parser.add_argument("--parallel-core-json", default="no_stall/research/parallel_civilizations.json")
    parser.add_argument("--diversity-coherence-json", default="no_stall/research/civilization_diversity_coherence.json")
    parser.add_argument("--multifeedback-json", default="no_stall/research/civilization_multifeedback.json")
    parser.add_argument("--mini-adapter-json", default="no_stall/research/civilization_mini_adapter.json")
    parser.add_argument("--constraints-config-json", default="no_stall/research/external_constraints_profile.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_external_constraints_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_external_constraints_history.jsonl")
    args = parser.parse_args()

    rows = build_external_constraints(
        parallel_core=_read_json(Path(args.parallel_core_json)),
        diversity_core=_read_json(Path(args.diversity_coherence_json)),
        multifeedback=_read_json(Path(args.multifeedback_json)),
        mini_adapter=_read_json(Path(args.mini_adapter_json)),
        constraints_cfg=_read_json(Path(args.constraints_config_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)

    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_external_constraints_json={p_out}")
    print(f"civilization_external_constraints_summary_json={p_summary}")
    print(f"civilization_external_constraints_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
