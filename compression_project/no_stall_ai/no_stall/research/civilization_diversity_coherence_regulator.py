"""Civilization Diversity & Coherence Regulator (52nd line)."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from statistics import pstdev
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


def build_regulator(
    parallel_core: Dict[str, Any],
    parallel_summary: Dict[str, Any],
    structural_coherence: Dict[str, Any],
    structural_field: Dict[str, Any],
    multifeedback: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    divergence = _clip(
        _safe_float(parallel_summary.get("civilization_divergence_score"), _safe_float(parallel_core.get("civilization_divergence_score"), 0.0)),
        0.0,
        1.0,
    )
    interaction = _clip(
        _safe_float(parallel_summary.get("interaction_strength"), _safe_float(parallel_core.get("interaction_strength"), 0.0)),
        0.0,
        1.0,
    )
    merged_count = int(_safe_float(parallel_summary.get("merged_count"), len(parallel_core.get("merged_pairs", []))))
    forked_count = int(_safe_float(parallel_summary.get("forked_count"), len(parallel_core.get("forked_civilizations", []))))
    eliminated_count = int(_safe_float(parallel_summary.get("eliminated_count"), len(parallel_core.get("eliminated_civilizations", []))))
    num_civs = max(1, int(_safe_float(parallel_summary.get("num_civilizations"), _safe_float(parallel_core.get("num_civilizations"), 1))))

    stability_map = parallel_core.get("civilization_stability", {}) if isinstance(parallel_core.get("civilization_stability"), dict) else {}
    st_values = [_clip(_safe_float(v), 0.0, 1.0) for v in stability_map.values()]
    stability_mean = _clip(sum(st_values) / max(1, len(st_values)), 0.0, 1.0)
    stability_spread = _clip(pstdev(st_values) if len(st_values) > 1 else 0.0, 0.0, 1.0)

    coherence_index = _clip(
        0.45 * _clip(_safe_float(structural_coherence.get("coherence_index"), 0.5), 0.0, 1.0)
        + 0.35 * interaction
        + 0.20 * stability_mean,
        0.0,
        1.0,
    )
    diversity_index = _clip(
        0.55 * divergence
        + 0.20 * _clip(forked_count / max(1, num_civs), 0.0, 1.0)
        + 0.15 * stability_spread
        + 0.10 * _clip(eliminated_count / max(1, num_civs), 0.0, 1.0),
        0.0,
        1.0,
    )

    if divergence < 0.20 and interaction > 0.80:
        regulator_phase = "diversify"
    elif divergence > 0.70 and interaction < 0.40:
        regulator_phase = "cohere"
    else:
        regulator_phase = "rebalance"

    k_base = 1.0
    interaction_decay_k = round(_clip(k_base + (0.35 - divergence), 0.5, 1.8), 4)
    behavior_shift_pct = round(_clip(0.05 + (0.25 - divergence), 0.05, 0.15), 4)
    tensor_noise_pct = round(_clip(0.03 + (0.20 - divergence) * 0.4, 0.02, 0.12), 4)
    merge_threshold_scale = round(_clip(0.85 - max(0.0, 0.25 - divergence) * 1.2, 0.60, 1.15), 4)

    coherence_decay = round(_clip((interaction - 0.75) * 0.4, 0.0, 0.20), 4)
    coherence_boost = round(_clip((0.35 - interaction) * 0.5, 0.0, 0.20), 4)

    field_strength = _clip(_safe_float(structural_field.get("field_strength"), 0.5), 0.0, 1.0)
    feedback_conf = _clip(_safe_float(multifeedback.get("cycle_stability_score"), 0.5), 0.0, 1.0)

    actions: List[Dict[str, Any]] = []
    if regulator_phase == "diversify":
        actions = [
            {"action": "inject_structural_noise", "strength": tensor_noise_pct, "reason": "low_divergence"},
            {"action": "increase_behavior_vector_shift", "strength": behavior_shift_pct, "reason": "high_interaction"},
            {"action": "tighten_merge_threshold", "strength": round(1.0 - merge_threshold_scale, 4), "reason": "prevent_over_merge"},
            {"action": "enforce_civilization_refork", "strength": round(_clip((0.25 - divergence) * 2.0, 0.0, 1.0), 4), "reason": "divergence_too_low"},
        ]
    elif regulator_phase == "cohere":
        actions = [
            {"action": "boost_inter_civ_alignment", "strength": coherence_boost, "reason": "high_divergence"},
            {"action": "reduce_vector_noise", "strength": round(_clip(0.10 - tensor_noise_pct, 0.0, 0.10), 4), "reason": "stability_recovery"},
            {"action": "widen_merge_threshold", "strength": round(_clip(merge_threshold_scale - 1.0, 0.0, 0.25), 4), "reason": "enable_convergence"},
        ]
    else:
        actions = [
            {"action": "normalize_diversity_coherence_balance", "strength": round(_clip(abs(diversity_index - coherence_index), 0.0, 1.0), 4), "reason": "balance_control"},
            {"action": "maintain_adaptive_decay", "strength": interaction_decay_k, "reason": "interaction_regularization"},
        ]

    expected_divergence_shift = round(
        _clip(
            0.35 * behavior_shift_pct
            + 0.25 * tensor_noise_pct
            + 0.20 * (1.0 - merge_threshold_scale)
            - 0.20 * coherence_decay,
            -1.0,
            1.0,
        ),
        4,
    )
    expected_coherence_shift = round(
        _clip(
            0.30 * feedback_conf
            + 0.25 * coherence_boost
            - 0.25 * coherence_decay
            - 0.20 * tensor_noise_pct,
            -1.0,
            1.0,
        ),
        4,
    )

    risk_level = "Low"
    if field_strength > 0.75 or eliminated_count >= 1:
        risk_level = "Medium"
    if field_strength > 0.90 or eliminated_count >= 2:
        risk_level = "High"

    output = {
        "timestamp": ts,
        "regulator_phase": regulator_phase,
        "num_civilizations": num_civs,
        "diversity_index": round(diversity_index, 4),
        "coherence_index": round(coherence_index, 4),
        "divergence_score": round(divergence, 4),
        "interaction_strength": round(interaction, 4),
        "stability_mean": round(stability_mean, 4),
        "stability_spread": round(stability_spread, 4),
        "merged_count": merged_count,
        "forked_count": forked_count,
        "eliminated_count": eliminated_count,
        "global_adjustments": {
            "interaction_decay_k": interaction_decay_k,
            "behavior_shift_pct": behavior_shift_pct,
            "tensor_noise_pct": tensor_noise_pct,
            "merge_threshold_scale": merge_threshold_scale,
            "coherence_decay": coherence_decay,
            "coherence_boost": coherence_boost,
        },
        "actions": actions,
        "expected_effect": {
            "expected_divergence_shift": expected_divergence_shift,
            "expected_coherence_shift": expected_coherence_shift,
        },
        "risk_level": risk_level,
    }

    summary = {
        "regulator_phase": regulator_phase,
        "diversity_index": output["diversity_index"],
        "coherence_index": output["coherence_index"],
        "divergence_score": output["divergence_score"],
        "interaction_strength": output["interaction_strength"],
        "merged_count": merged_count,
        "forked_count": forked_count,
        "eliminated_count": eliminated_count,
        "top_action": actions[0]["action"] if actions else "",
    }
    history_row = {
        "timestamp": ts,
        "regulator_phase": regulator_phase,
        "diversity_index": output["diversity_index"],
        "coherence_index": output["coherence_index"],
        "divergence_score": output["divergence_score"],
        "interaction_strength": output["interaction_strength"],
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Diversity & Coherence Regulator.")
    parser.add_argument("--parallel-core-json", default="no_stall/research/parallel_civilizations.json")
    parser.add_argument("--parallel-summary-json", default="no_stall/research/parallel_civilizations_summary.json")
    parser.add_argument("--structural-coherence-json", default="no_stall/research/civilization_structural_coherence.json")
    parser.add_argument("--structural-field-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--multifeedback-json", default="no_stall/research/civilization_multifeedback.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_diversity_coherence.json")
    parser.add_argument("--actions-json", default="no_stall/research/civilization_diversity_coherence_actions.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_diversity_coherence_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_diversity_coherence_history.jsonl")
    args = parser.parse_args()

    rows = build_regulator(
        parallel_core=_read_json(Path(args.parallel_core_json)),
        parallel_summary=_read_json(Path(args.parallel_summary_json)),
        structural_coherence=_read_json(Path(args.structural_coherence_json)),
        structural_field=_read_json(Path(args.structural_field_json)),
        multifeedback=_read_json(Path(args.multifeedback_json)),
    )

    p_out = Path(args.output_json)
    p_actions = Path(args.actions_json)
    p_summary = Path(args.summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)

    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_actions.write_text(json.dumps(rows["output"].get("actions", []), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_diversity_coherence_json={p_out}")
    print(f"civilization_diversity_coherence_actions_json={p_actions}")
    print(f"civilization_diversity_coherence_summary_json={p_summary}")
    print(f"civilization_diversity_coherence_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
