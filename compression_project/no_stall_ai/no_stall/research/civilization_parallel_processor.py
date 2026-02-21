"""Parallel Civilizations processor (51st line)."""

from __future__ import annotations

import argparse
import json
import math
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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _norm_vec(v: Dict[str, Any]) -> Dict[str, float]:
    signal = _safe_float(v.get("signal"), 0.0)
    constraint = _safe_float(v.get("constraint"), 0.0)
    delta = _safe_float(v.get("delta"), 0.0)
    n = math.sqrt(signal * signal + constraint * constraint + delta * delta)
    if n <= 1e-9:
        return {"signal": 0.0, "constraint": 0.0, "delta": 0.0}
    return {"signal": signal / n, "constraint": constraint / n, "delta": delta / n}


def _cosine_distance(a: Dict[str, float], b: Dict[str, float]) -> float:
    an = _norm_vec(a)
    bn = _norm_vec(b)
    dot = an["signal"] * bn["signal"] + an["constraint"] * bn["constraint"] + an["delta"] * bn["delta"]
    dot = _clip(dot, -1.0, 1.0)
    return _clip(1.0 - dot, 0.0, 2.0) / 2.0


def _instance_seed(
    idx: int,
    base_field: float,
    base_tension: float,
    base_behavior: Dict[str, float],
    base_feedback_conf: float,
    base_darwin_pressure: float,
    base_mini_coherence: float,
) -> Dict[str, Any]:
    # Keep deterministic offsets so repeated runs are comparable.
    offsets = [0.0, 0.08, -0.06, 0.13, -0.11]
    o = offsets[idx % len(offsets)]
    return {
        "id": f"civilization_{chr(ord('A') + idx)}",
        "field_strength": round(_clip(base_field + o * 0.7, 0.0, 1.0), 4),
        "tension_norm": round(_clip(base_tension + o * 0.9, 0.0, 1.0), 4),
        "behavior_vector": {
            "signal": round(_clip(base_behavior["signal"] + o * 0.15, -1.0, 1.0), 4),
            "constraint": round(_clip(base_behavior["constraint"] - o * 0.10, -1.0, 1.0), 4),
            "delta": round(_clip(base_behavior["delta"] + o * 0.12, -1.0, 1.0), 4),
        },
        "feedback_confidence": round(_clip(base_feedback_conf + o * 0.45, 0.0, 1.0), 4),
        "darwin_pressure": round(_clip(base_darwin_pressure + o * 0.55, 0.0, 1.0), 4),
        "mini_coherence": round(_clip(base_mini_coherence - o * 0.40, 0.0, 1.0), 4),
    }


def _distance(a: Dict[str, Any], b: Dict[str, Any], w: Dict[str, float]) -> float:
    df = abs(_safe_float(a.get("field_strength")) - _safe_float(b.get("field_strength")))
    dt = abs(_safe_float(a.get("tension_norm")) - _safe_float(b.get("tension_norm")))
    db = _cosine_distance(a.get("behavior_vector", {}), b.get("behavior_vector", {}))
    dc = abs(_safe_float(a.get("feedback_confidence")) - _safe_float(b.get("feedback_confidence")))
    dd = abs(_safe_float(a.get("darwin_pressure")) - _safe_float(b.get("darwin_pressure")))
    dm = abs(_safe_float(a.get("mini_coherence")) - _safe_float(b.get("mini_coherence")))
    d = w["field"] * df + w["tension"] * dt + w["behavior"] * db + w["feedback"] * dc + w["darwin"] * dd + w["mini"] * dm
    return _clip(d, 0.0, 1.0)


def _interaction(k: float, d: float, behavior_vec: Dict[str, Any]) -> Dict[str, float]:
    scale = k * math.exp(-d)
    return {
        "signal": round(_clip(_safe_float(behavior_vec.get("signal")) * scale, -1.0, 1.0), 4),
        "constraint": round(_clip(_safe_float(behavior_vec.get("constraint")) * scale, -1.0, 1.0), 4),
        "delta": round(_clip(_safe_float(behavior_vec.get("delta")) * scale, -1.0, 1.0), 4),
    }


def build_parallel_civilizations(
    structural_field: Dict[str, Any],
    behavior_feedback: Dict[str, Any],
    mini_adapter: Dict[str, Any],
    multifeedback: Dict[str, Any],
    darwin_source: Dict[str, Any],
    num_civilizations: int,
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    base_field = _clip(_safe_float(structural_field.get("field_strength"), 0.5), 0.0, 1.0)
    tensor = structural_field.get("tension_tensor", {}) if isinstance(structural_field.get("tension_tensor"), dict) else {}
    base_tension = _clip(
        _safe_float(structural_field.get("tension_tensor_norm"), _safe_float(tensor.get("xx"), 0.3)),
        0.0,
        1.0,
    )
    base_behavior = {
        "signal": _safe_float(mini_adapter.get("mini_action_bias", {}).get("signal"), 0.1),
        "constraint": _safe_float(mini_adapter.get("mini_action_bias", {}).get("constraint"), 0.0),
        "delta": _safe_float(mini_adapter.get("mini_action_bias", {}).get("delta"), 0.1),
    }
    base_feedback_conf = _clip(
        _safe_float(
            behavior_feedback.get("feedback_metrics", {}).get("feedback_confidence"),
            _safe_float(multifeedback.get("cycle_stability_score"), 0.5),
        ),
        0.0,
        1.0,
    )
    base_darwin_pressure = _clip(
        _safe_float(multifeedback.get("darwin_adaptive_pressure"), _safe_float(darwin_source.get("mutation_pressure"), 0.4)),
        0.0,
        1.0,
    )
    base_mini_coherence = _clip(
        _safe_float(multifeedback.get("mini_metrics", {}).get("mini_coherence_score"), _safe_float(mini_adapter.get("civilization_influence_strength"), 0.55)),
        0.0,
        1.0,
    )

    civs = [
        _instance_seed(
            idx=i,
            base_field=base_field,
            base_tension=base_tension,
            base_behavior=base_behavior,
            base_feedback_conf=base_feedback_conf,
            base_darwin_pressure=base_darwin_pressure,
            base_mini_coherence=base_mini_coherence,
        )
        for i in range(max(3, min(5, num_civilizations)))
    ]

    # Weight composition by current influence levels.
    civ_influence = _clip(_safe_float(multifeedback.get("evolution_coupling_index"), 0.5), 0.0, 1.0)
    darwin_influence = _clip(base_darwin_pressure, 0.0, 1.0)
    mini_influence = _clip(base_mini_coherence, 0.0, 1.0)
    s = civ_influence + darwin_influence + mini_influence
    if s <= 1e-9:
        s = 1.0
    w = {
        "field": round(0.20 + 0.15 * civ_influence / s, 4),
        "tension": round(0.20 + 0.15 * civ_influence / s, 4),
        "behavior": round(0.20 + 0.15 * mini_influence / s, 4),
        "feedback": round(0.10 + 0.10 * civ_influence / s, 4),
        "darwin": round(0.15 + 0.10 * darwin_influence / s, 4),
        "mini": round(0.10 + 0.10 * mini_influence / s, 4),
    }

    ids = [c["id"] for c in civs]
    distance_rows: List[List[float]] = []
    interaction_rows: List[Dict[str, Any]] = []
    pair_distances: List[float] = []
    k = 0.7

    for i, src in enumerate(civs):
        row: List[float] = []
        for j, dst in enumerate(civs):
            if i == j:
                d = 0.0
            else:
                d = _distance(src, dst, w)
                pair_distances.append(d)
                interaction_rows.append(
                    {
                        "from": src["id"],
                        "to": dst["id"],
                        "distance": round(d, 4),
                        "vector": _interaction(k, d, src.get("behavior_vector", {})),
                    }
                )
            row.append(round(d, 4))
        distance_rows.append(row)

    cds = _clip(sum(pair_distances) / max(1, len(pair_distances)), 0.0, 1.0)

    civ_stability: Dict[str, float] = {}
    for civ in civs:
        stability = _clip(
            1.0
            - (
                0.40 * _safe_float(civ.get("darwin_pressure"))
                + 0.30 * abs(_safe_float(civ.get("tension_norm")) - 0.5)
                + 0.30 * (1.0 - _safe_float(civ.get("mini_coherence")))
            ),
            0.0,
            1.0,
        )
        civ_stability[civ["id"]] = round(stability, 4)

    local_divergence: Dict[str, float] = {}
    for i, cid in enumerate(ids):
        peers = [distance_rows[i][j] for j in range(len(ids)) if j != i]
        local_divergence[cid] = round(_clip(sum(peers) / max(1, len(peers)), 0.0, 1.0), 4)

    eliminated: List[str] = []
    forked: List[str] = []
    for cid in ids:
        st = civ_stability[cid]
        div = local_divergence[cid]
        if st < 0.35 and div < 0.22:
            eliminated.append(cid)
        elif div > 0.45 and st > 0.50:
            forked.append(cid)

    merges: List[Tuple[str, str]] = []
    merge_threshold = 0.18
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if distance_rows[i][j] < merge_threshold:
                merges.append((ids[i], ids[j]))

    interaction_strength = _clip(
        sum(math.exp(-d) for d in pair_distances) / max(1, len(pair_distances)),
        0.0,
        1.0,
    )
    phase = "competitive"
    if cds < 0.25:
        phase = "convergent"
    elif cds < 0.5:
        phase = "interactive"
    elif cds < 0.75:
        phase = "divergent"

    actions: List[Dict[str, Any]] = []
    if eliminated:
        actions.append({"action": "stabilize_low_divergence_civs", "targets": eliminated, "strength": round(_clip(1.0 - min(civ_stability[c] for c in eliminated), 0.0, 1.0), 4)})
    if merges:
        actions.append({"action": "hybridize_close_civs", "pairs": merges, "strength": round(_clip(1.0 - max(distance_rows[ids.index(a)][ids.index(b)] for a, b in merges), 0.0, 1.0), 4)})
    if forked:
        actions.append({"action": "fork_high_divergence_civs", "targets": forked, "strength": round(_clip(max(local_divergence[c] for c in forked), 0.0, 1.0), 4)})
    if not actions:
        actions.append({"action": "maintain_parallel_balance", "strength": round(_clip(interaction_strength, 0.0, 1.0), 4)})

    output = {
        "timestamp": ts,
        "parallel_phase": phase,
        "num_civilizations": len(civs),
        "civilizations": civs,
        "distance_weights": w,
        "parallel_civilization_tensor": {
            "labels": ids,
            "distance_matrix": distance_rows,
        },
        "interaction_rows": interaction_rows,
        "civilization_divergence_score": round(cds, 4),
        "civilization_stability": civ_stability,
        "local_divergence": local_divergence,
        "interaction_strength": round(interaction_strength, 4),
        "darwin_projection": {
            "survival_rate": round(_clip(_safe_float(darwin_source.get("survival_rate"), 0.55), 0.0, 1.0), 4),
            "mutation_pressure": round(_clip(_safe_float(darwin_source.get("mutation_pressure"), base_darwin_pressure), 0.0, 1.0), 4),
            "diversity_index": round(_clip(_safe_float(darwin_source.get("diversity_index"), 0.5), 0.0, 1.0), 4),
        },
        "eliminated_civilizations": eliminated,
        "forked_civilizations": forked,
        "merged_pairs": merges,
        "actions": actions,
    }
    summary = {
        "parallel_phase": phase,
        "num_civilizations": len(civs),
        "civilization_divergence_score": output["civilization_divergence_score"],
        "interaction_strength": output["interaction_strength"],
        "eliminated_count": len(eliminated),
        "forked_count": len(forked),
        "merged_count": len(merges),
        "top_action": actions[0]["action"] if actions else "",
    }
    history_row = {
        "timestamp": ts,
        "parallel_phase": phase,
        "civilization_divergence_score": output["civilization_divergence_score"],
        "interaction_strength": output["interaction_strength"],
        "eliminated_count": len(eliminated),
        "forked_count": len(forked),
        "merged_count": len(merges),
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel Civilizations processor.")
    parser.add_argument("--civilization-structural-field-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--civilization-behavior-evolution-feedback-json", default="no_stall/research/civilization_behavior_evolution_feedback.json")
    parser.add_argument("--civilization-mini-adapter-json", default="no_stall/research/civilization_mini_adapter.json")
    parser.add_argument("--civilization-multifeedback-json", default="no_stall/research/civilization_multifeedback.json")
    parser.add_argument("--darwin-source-json", default="no_stall/research/darwin_feedback_state.json")
    parser.add_argument("--num-civilizations", type=int, default=3)
    parser.add_argument("--output-json", default="no_stall/research/parallel_civilizations.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/parallel_civilizations_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/parallel_civilizations_history.jsonl")
    args = parser.parse_args()

    rows = build_parallel_civilizations(
        structural_field=_read_json(Path(args.civilization_structural_field_json)),
        behavior_feedback=_read_json(Path(args.civilization_behavior_evolution_feedback_json)),
        mini_adapter=_read_json(Path(args.civilization_mini_adapter_json)),
        multifeedback=_read_json(Path(args.civilization_multifeedback_json)),
        darwin_source=_read_json(Path(args.darwin_source_json)),
        num_civilizations=args.num_civilizations,
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"parallel_civilizations_json={p_out}")
    print(f"parallel_civilizations_summary_json={p_summary}")
    print(f"parallel_civilizations_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
