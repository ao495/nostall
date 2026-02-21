"""Civilization Mini/Darwin Adaptive Evolution Engine (55th line)."""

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


def _phase(iai: float, cp: float, aci: float) -> str:
    if cp > 0.72 and iai < 0.5:
        return "pressure_adaptation"
    if aci >= 0.5 and iai >= 0.5:
        return "adaptive_expansion"
    if iai < 0.4:
        return "stability_recovery"
    return "guided_evolution"


def build_adaptive_evolution(
    internal_adaptation: Dict[str, Any],
    external_constraints: Dict[str, Any],
    mini_adapter: Dict[str, Any],
    multifeedback: Dict[str, Any],
    parallel_core: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    iai = _clip(_safe_float(internal_adaptation.get("internal_adaptation_index"), 0.0), 0.0, 1.0)
    cp = _clip(_safe_float(external_constraints.get("constraint_pressure"), 0.0), 0.0, 1.0)
    aci = _clip(_safe_float(external_constraints.get("adaptive_constraint_index"), 0.0), 0.0, 1.0)
    mini_inf = _clip(_safe_float(mini_adapter.get("civilization_influence_strength"), 0.5), 0.0, 1.0)
    feedback_stability = _clip(_safe_float(multifeedback.get("cycle_stability_score"), 0.5), 0.0, 1.0)
    darwin_pressure = _clip(_safe_float(multifeedback.get("darwin_adaptive_pressure"), 0.4), 0.0, 1.0)
    divergence = _clip(_safe_float(parallel_core.get("civilization_divergence_score"), 0.0), 0.0, 1.0)

    phase = _phase(iai, cp, aci)

    # Mini-side adaptive controls
    mini_drift_adapt = _clip(0.35 * iai + 0.25 * aci - 0.30 * cp + 0.20 * divergence, -1.0, 1.0)
    mini_xp_multiplier = _clip(0.75 + 0.30 * iai + 0.20 * mini_inf - 0.25 * cp, 0.4, 1.6)
    mini_action_flex = _clip(0.60 + 0.35 * aci + 0.20 * divergence - 0.15 * darwin_pressure, 0.2, 1.5)

    # Darwin-side adaptive controls
    mutation_range = _clip(0.80 + 0.30 * divergence + 0.20 * aci - 0.25 * cp, 0.3, 1.8)
    selection_pressure = _clip(0.85 + 0.35 * cp - 0.20 * divergence + 0.10 * feedback_stability, 0.5, 1.8)
    survival_bias = _clip(0.90 + 0.20 * iai - 0.15 * cp + 0.10 * mini_inf, 0.5, 1.6)

    # Evolution coupling
    adaptive_evolution_index = _clip(
        0.25 * iai + 0.20 * aci + 0.20 * feedback_stability + 0.20 * mini_inf + 0.15 * (1.0 - darwin_pressure),
        0.0,
        1.0,
    )
    eco_sync_score = _clip(
        0.35 * adaptive_evolution_index + 0.30 * (1.0 - abs(mutation_range - 1.0)) + 0.20 * (1.0 - abs(selection_pressure - 1.0)) + 0.15 * (1.0 - abs(mini_xp_multiplier - 1.0)),
        0.0,
        1.0,
    )

    actions: List[Dict[str, Any]] = []
    if phase == "pressure_adaptation":
        actions = [
            {"action": "reduce_mutation_spread", "strength": round(_clip(cp, 0.0, 1.0), 4), "reason": "high_pressure"},
            {"action": "stabilize_mini_drift", "strength": round(_clip(abs(mini_drift_adapt), 0.0, 1.0), 4), "reason": "protect_ecosystem"},
        ]
    elif phase == "adaptive_expansion":
        actions = [
            {"action": "expand_mini_role_diversity", "strength": round(_clip(divergence + 0.2, 0.0, 1.0), 4), "reason": "high_adaptive_capacity"},
            {"action": "widen_darwin_mutation_range", "strength": round(_clip(mutation_range - 1.0, 0.0, 1.0), 4), "reason": "exploration_window"},
        ]
    elif phase == "stability_recovery":
        actions = [
            {"action": "boost_survival_bias", "strength": round(_clip(survival_bias - 0.8, 0.0, 1.0), 4), "reason": "recovery_mode"},
            {"action": "compress_action_flexibility", "strength": round(_clip(1.0 - mini_action_flex, 0.0, 1.0), 4), "reason": "avoid_chaos"},
        ]
    else:
        actions = [
            {"action": "maintain_guided_adaptation", "strength": round(adaptive_evolution_index, 4), "reason": "balanced_growth"}
        ]

    output = {
        "timestamp": ts,
        "adaptive_evolution_phase": phase,
        "adaptive_evolution_index": round(adaptive_evolution_index, 4),
        "ecosystem_sync_score": round(eco_sync_score, 4),
        "mini_adaptation": {
            "drift_adapt": round(mini_drift_adapt, 4),
            "xp_multiplier": round(mini_xp_multiplier, 4),
            "action_flexibility": round(mini_action_flex, 4),
        },
        "darwin_adaptation": {
            "mutation_range": round(mutation_range, 4),
            "selection_pressure": round(selection_pressure, 4),
            "survival_bias": round(survival_bias, 4),
        },
        "actions": actions,
    }
    summary = {
        "adaptive_evolution_phase": phase,
        "adaptive_evolution_index": output["adaptive_evolution_index"],
        "ecosystem_sync_score": output["ecosystem_sync_score"],
        "mini_xp_multiplier": output["mini_adaptation"]["xp_multiplier"],
        "darwin_selection_pressure": output["darwin_adaptation"]["selection_pressure"],
        "top_action": actions[0]["action"] if actions else "",
    }
    history_row = {
        "timestamp": ts,
        "adaptive_evolution_phase": phase,
        "adaptive_evolution_index": output["adaptive_evolution_index"],
        "ecosystem_sync_score": output["ecosystem_sync_score"],
        "mini_xp_multiplier": output["mini_adaptation"]["xp_multiplier"],
        "darwin_selection_pressure": output["darwin_adaptation"]["selection_pressure"],
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Mini/Darwin Adaptive Evolution Engine.")
    parser.add_argument("--internal-adaptation-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--external-constraints-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--mini-adapter-json", default="no_stall/research/civilization_mini_adapter.json")
    parser.add_argument("--multifeedback-json", default="no_stall/research/civilization_multifeedback.json")
    parser.add_argument("--parallel-core-json", default="no_stall/research/parallel_civilizations.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_mini_darwin_adaptive_evolution_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_mini_darwin_adaptive_evolution_history.jsonl")
    args = parser.parse_args()

    rows = build_adaptive_evolution(
        internal_adaptation=_read_json(Path(args.internal_adaptation_json)),
        external_constraints=_read_json(Path(args.external_constraints_json)),
        mini_adapter=_read_json(Path(args.mini_adapter_json)),
        multifeedback=_read_json(Path(args.multifeedback_json)),
        parallel_core=_read_json(Path(args.parallel_core_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_mini_darwin_adaptive_evolution_json={p_out}")
    print(f"civilization_mini_darwin_adaptive_evolution_summary_json={p_summary}")
    print(f"civilization_mini_darwin_adaptive_evolution_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
