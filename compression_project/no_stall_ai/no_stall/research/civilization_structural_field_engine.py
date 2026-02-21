"""Civilization Structural-Field engine (46th line)."""

from __future__ import annotations

import argparse
import json
import math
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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _tensor_norm(t: Dict[str, float]) -> float:
    return math.sqrt(sum((float(v) ** 2 for v in t.values())))


def _phase(field_strength: float, tension_norm: float, entropy_score: float, coherence_index: float) -> str:
    if field_strength > 0.65 or tension_norm > 0.55:
        return "Tension"
    if entropy_score > 0.60:
        return "Disorder"
    if coherence_index > 0.70:
        return "Align"
    return "Collapse"


def _phase_actions(
    phase: str,
    pressure_level: float,
    entropy_score: float,
    nav: Dict[str, float],
    tension_norm: float,
) -> List[Dict[str, Any]]:
    if phase == "Tension":
        return [
            {"action": "stabilize_field", "strength": round(_clip(0.5 * pressure_level + 0.2, 0.0, 1.0), 4), "reason": "pressure_over_threshold"},
            {"action": "reduce_tension", "strength": round(_clip(tension_norm, 0.0, 1.0), 4), "reason": "tensor_norm_high"},
            {"action": "patch_pressure_spikes", "strength": round(_clip(pressure_level * 0.8, 0.0, 1.0), 4), "reason": "local_spikes_detected"},
        ]
    if phase == "Disorder":
        return [
            {"action": "rebuild_clusters", "strength": round(_clip(entropy_score, 0.0, 1.0), 4), "reason": "entropy_high"},
            {"action": "re_anchor_causal_paths", "strength": round(_clip(0.6 * entropy_score + 0.2, 0.0, 1.0), 4), "reason": "causal_scatter"},
        ]
    if phase == "Align":
        return [
            {"action": "amplify_coherent_flows", "strength": round(_clip(0.45 + 0.4 * abs(nav.get("signal", 0.0)), 0.0, 1.0), 4), "reason": "coherence_ready"},
            {"action": "reweight_nodes_for_symmetry", "strength": round(_clip(0.3 + 0.3 * abs(nav.get("constraint", 0.0)), 0.0, 1.0), 4), "reason": "symmetry_optimization"},
        ]
    return [
        {"action": "collapse_sparse_regions", "strength": round(_clip(0.4 + 0.3 * pressure_level, 0.0, 1.0), 4), "reason": "collapse_phase_default"},
        {"action": "redirect_field", "axis": "signal", "strength": round(_clip(abs(nav.get("signal", 0.0)) + 0.1, 0.0, 1.0), 4), "reason": "pressure_gt_cohesion"},
    ]


def build_structural_field(
    structural_coherence: Dict[str, Any],
    structural_evolution: Dict[str, Any],
    structural_intelligence: Dict[str, Any],
    lattice: Dict[str, Any],
    navigation: Dict[str, Any],
) -> Dict[str, Any]:
    ts = datetime.now(timezone.utc).isoformat()

    coherence_index = _clip(_safe_float(structural_coherence.get("coherence_index"), 0.0), 0.0, 1.0)
    fracture_score = _clip(_safe_float(structural_coherence.get("fracture_score"), 0.0), 0.0, 1.0)
    entropy_score = _clip(_safe_float(structural_coherence.get("entropy_score"), 0.0), 0.0, 1.0)
    cluster_harmony = _clip(_safe_float(structural_coherence.get("cluster_harmony"), 0.0), 0.0, 1.0)
    weak_point_pressure = _clip(_safe_float(structural_evolution.get("weak_point_pressure"), 0.0), 0.0, 1.0)
    structural_pressure = _clip(_safe_float(structural_evolution.get("structural_pressure"), 0.0), 0.0, 1.0)
    redundancy_score = _clip(_safe_float(structural_coherence.get("redundancy_score"), 0.0), 0.0, 1.0)

    field_strength = _clip(
        0.35 * structural_pressure
        + 0.25 * (1.0 - coherence_index)
        + 0.20 * entropy_score
        + 0.20 * fracture_score,
        0.0,
        1.0,
    )

    nodes = lattice.get("nodes", []) if isinstance(lattice.get("nodes"), list) else []
    pressure_field: Dict[str, float] = {}
    center_scores: Dict[str, float] = {}
    for n in nodes:
        if not isinstance(n, dict):
            continue
        node_id = str(n.get("id", ""))
        if not node_id:
            continue
        # Approximate inverse distance with centrality-like proxy when coordinates are absent.
        c = _safe_float(n.get("centrality"), _safe_float(n.get("strength"), 0.0))
        center_scores[node_id] = _clip(c, 0.0, 1.0)

    if not center_scores:
        center_scores = {f"n{i}": 0.5 for i in range(max(1, len(nodes)))}

    for node_id, cent in center_scores.items():
        inv_dist = 1.0 / max(0.1, 1.0 - cent + 0.1)
        pressure_field[node_id] = round(_clip(weak_point_pressure * inv_dist * 0.5, 0.0, 1.0), 4)

    clusters: Dict[str, int] = {}
    for n in nodes:
        if isinstance(n, dict):
            c = str(n.get("cluster", "unknown"))
            clusters[c] = clusters.get(c, 0) + 1
    cohesion_field = {
        c: round(_clip(size * cluster_harmony * (1.0 - entropy_score) / max(1.0, len(nodes)), 0.0, 1.0), 4)
        for c, size in clusters.items()
    }

    nav_vec = navigation.get("navigation_vector", {}) if isinstance(navigation.get("navigation_vector"), dict) else {}
    nav = {
        "signal": _safe_float(nav_vec.get("signal"), _safe_float(navigation.get("direction", {}).get("signal"), 0.0)),
        "constraint": _safe_float(nav_vec.get("constraint"), _safe_float(navigation.get("direction", {}).get("constraint"), 0.0)),
        "delta": _safe_float(nav_vec.get("delta"), _safe_float(navigation.get("direction", {}).get("delta"), 0.0)),
    }
    potential_field = {
        "signal": round(nav["signal"] * (1.0 - fracture_score), 4),
        "constraint": round(nav["constraint"] * cluster_harmony, 4),
        "delta": round(nav["delta"] * entropy_score, 4),
    }

    pressure_level = sum(pressure_field.values()) / max(1, len(pressure_field))
    cohesion_level = sum(cohesion_field.values()) / max(1, len(cohesion_field) if cohesion_field else 1)
    harmony = cluster_harmony
    pressure = pressure_level
    entropy = entropy_score
    redundancy = redundancy_score
    fracture = fracture_score

    tension_tensor = {
        "xx": round(pressure - cohesion_level, 4),
        "xy": round(fracture * entropy, 4),
        "xz": round(fracture * harmony, 4),
        "yx": round(fracture * entropy, 4),
        "yy": round(entropy - harmony, 4),
        "yz": round(redundancy * pressure, 4),
        "zx": round(fracture * harmony, 4),
        "zy": round(redundancy * pressure, 4),
        "zz": round(redundancy - harmony, 4),
    }
    tension_tensor_norm = round(_clip(_tensor_norm(tension_tensor), 0.0, 5.0), 4)

    field_phase = _phase(field_strength, tension_tensor_norm, entropy_score, coherence_index)
    field_actions = _phase_actions(field_phase, pressure_level, entropy_score, nav, tension_tensor_norm)

    output = {
        "timestamp": ts,
        "field_strength": round(field_strength, 4),
        "pressure_field": pressure_field,
        "cohesion_field": cohesion_field,
        "potential_field": potential_field,
        "tension_tensor": tension_tensor,
        "tension_tensor_norm": tension_tensor_norm,
        "field_phase": field_phase,
        "field_actions": field_actions,
    }

    top_pressure = sorted(pressure_field.items(), key=lambda kv: kv[1], reverse=True)[:5]
    summary = {
        "field_strength": output["field_strength"],
        "field_phase": field_phase,
        "tension_tensor_norm": tension_tensor_norm,
        "top_pressure_node": top_pressure[0][0] if top_pressure else "",
        "top_action": field_actions[0]["action"] if field_actions else "",
        "coherence_index": round(coherence_index, 4),
    }

    history_row = {
        "timestamp": ts,
        "field_strength": output["field_strength"],
        "field_phase": field_phase,
        "tension_tensor_norm": tension_tensor_norm,
        "top_action": summary["top_action"],
    }
    return {"output": output, "summary": summary, "history": history_row}


def main() -> None:
    parser = argparse.ArgumentParser(description="Civilization Structural-Field engine.")
    parser.add_argument("--civilization-structural-coherence-json", default="no_stall/research/civilization_structural_coherence.json")
    parser.add_argument("--civilization-structural-evolution-json", default="no_stall/research/civilization_structural_evolution.json")
    parser.add_argument("--civilization-structural-intelligence-json", default="no_stall/research/civilization_structural_intelligence.json")
    parser.add_argument("--civilization-lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--civilization-navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--output-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_structural_field_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_structural_field_history.jsonl")
    args = parser.parse_args()

    rows = build_structural_field(
        structural_coherence=_read_json(Path(args.civilization_structural_coherence_json)),
        structural_evolution=_read_json(Path(args.civilization_structural_evolution_json)),
        structural_intelligence=_read_json(Path(args.civilization_structural_intelligence_json)),
        lattice=_read_json(Path(args.civilization_lattice_json)),
        navigation=_read_json(Path(args.civilization_navigation_json)),
    )

    p_out = Path(args.output_json)
    p_summary = Path(args.output_summary_json)
    p_hist = Path(args.history_jsonl)
    p_out.parent.mkdir(parents=True, exist_ok=True)
    p_out.write_text(json.dumps(rows["output"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    p_summary.write_text(json.dumps(rows["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with p_hist.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rows["history"], ensure_ascii=False) + "\n")

    print(f"civilization_structural_field_json={p_out}")
    print(f"civilization_structural_field_summary_json={p_summary}")
    print(f"civilization_structural_field_history_jsonl={p_hist}")


if __name__ == "__main__":
    main()
