"""Insight Steering engine (24th line)."""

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
    except (json.JSONDecodeError, OSError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                rows.append(payload)
    return rows


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def _vector_from_node(node: Dict[str, Any]) -> float:
    avg_delta = _safe_float(node.get("avg_delta"), 0.0)
    density = _safe_float(node.get("density"), 1.0)
    # Map concept feature to scalar "direction vector" in [0,1].
    v = 0.5 + 0.4 * max(-1.0, min(1.0, avg_delta)) + 0.1 * _clamp01(density / 5.0)
    return _clamp01(v)


def _weighted_centroid(nodes: List[Dict[str, Any]]) -> float:
    if not nodes:
        return 0.5
    ws = []
    vs = []
    for n in nodes:
        w = max(1.0, _safe_float(n.get("density"), 1.0))
        ws.append(w)
        vs.append(_vector_from_node(n))
    return _clamp01(sum(v * w for v, w in zip(vs, ws)) / max(1.0, sum(ws)))


def _law_vector(drift_summary: Dict[str, Any]) -> Dict[str, float]:
    laws = drift_summary.get("laws", {}) if isinstance(drift_summary.get("laws"), dict) else {}
    if not laws:
        return {"value": 0.0, "strength": 0.0, "sign_norm": 0.5}

    values = []
    for row in laws.values():
        adoption = _safe_float(row.get("current_adoption_rate"), 0.0)
        current_strength = _safe_float(row.get("current_strength"), 0.0)
        peak_strength = _safe_float(row.get("peak_strength"), current_strength)
        # Positive drift proxy: strength lift + adoption support.
        lift = (current_strength - 0.40) + 0.5 * max(0.0, peak_strength - current_strength)
        val = lift + (adoption - 0.5) * 0.4
        values.append(val)

    mean_val = sum(values) / len(values)
    strength = _clamp01(abs(mean_val))
    sign_norm = 1.0 if mean_val > 0 else 0.0
    return {"value": mean_val, "strength": strength, "sign_norm": sign_norm}


def _priority_signal_vector(priority_ranked: List[Dict[str, Any]], top_n: int = 10) -> float:
    if not priority_ranked:
        return 0.5
    top = sorted(priority_ranked, key=lambda x: _safe_float(x.get("priority"), 0.0), reverse=True)[:top_n]
    if not top:
        return 0.5
    return _clamp01(sum(_safe_float(x.get("priority"), 0.0) for x in top) / len(top))


def build_steering_profile(
    flow_profile: Dict[str, Any],
    starmap: Dict[str, Any],
    drift_summary: Dict[str, Any],
    priority_ranked: List[Dict[str, Any]],
    generated_insights: List[Dict[str, Any]],
) -> Dict[str, Any]:
    nodes = starmap.get("nodes", []) if isinstance(starmap.get("nodes"), list) else []
    growing_nodes = [n for n in nodes if str(n.get("status", "")) == "GROWING"]
    decline_nodes = [n for n in nodes if str(n.get("status", "")) in {"DECLINE", "RETIRED"}]
    unlinked_nodes = [n for n in nodes if str(n.get("status", "")) == "UNLINKED"]

    vector_growing = _weighted_centroid(growing_nodes)
    vector_decline = _weighted_centroid(decline_nodes)
    vector_unlinked = _weighted_centroid(unlinked_nodes)

    signal = flow_profile.get("signal", {}) if isinstance(flow_profile.get("signal"), dict) else {}
    ratio = flow_profile.get("ratio", {}) if isinstance(flow_profile.get("ratio"), dict) else {}
    decline_ratio = _safe_float(signal.get("decline_ratio"), 0.0)
    density_balance = _safe_float(signal.get("density_balance"), 0.5)
    flow_rate = _safe_float(flow_profile.get("flow_rate"), 0.0)
    novelty_ratio = _safe_float(ratio.get("novelty"), 0.0)
    repair_ratio = _safe_float(ratio.get("repair"), 0.0)

    priority_signal_vector = _priority_signal_vector(priority_ranked, top_n=10)
    law_v = _law_vector(drift_summary)
    law_vector_sign = law_v["sign_norm"]
    law_vector_strength = law_v["strength"]

    signal_direction = (
        0.40 * priority_signal_vector
        + 0.30 * vector_growing
        + 0.20 * vector_unlinked
        + 0.10 * (1.0 - vector_decline)
    )
    signal_direction = _clamp01(signal_direction)

    constraint_bias = (
        0.50 * (1.0 - decline_ratio)
        + 0.30 * density_balance
        + 0.20 * law_vector_sign
    )
    constraint_bias = _clamp01(constraint_bias)

    delta_profile = (
        0.60 * flow_rate
        + 0.20 * novelty_ratio
        + 0.20 * law_vector_strength
    )
    delta_profile = _clamp01(delta_profile)

    mode = "Balanced"
    notes: List[str] = []
    if decline_ratio > 0.6 and repair_ratio >= 0.5:
        mode = "Recovery->Stabilize"
        notes.append("DECLINE cluster dominant")
    elif novelty_ratio > 0.3:
        mode = "Exploration->Expand"
        notes.append("UNLINKED pressure detected")
    elif _safe_float(ratio.get("priority"), 0.0) > 0.5:
        mode = "Growth->Reinforce"
        notes.append("PRIORITY ratio high")
    else:
        mode = "Balanced->Maintain"

    notes.append(f"flow_rate={flow_rate:.3f}")
    notes.append(f"repair_ratio={repair_ratio:.3f}")
    notes.append(f"generated_insights_recent={len(generated_insights)}")

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "direction": {
            "signal": round(signal_direction, 6),
            "constraint": round(constraint_bias, 6),
            "delta": round(delta_profile, 6),
        },
        "state": {
            "mode": mode,
            "notes": notes,
        },
        "components": {
            "vector_growing": round(vector_growing, 6),
            "vector_decline": round(vector_decline, 6),
            "vector_unlinked": round(vector_unlinked, 6),
            "priority_signal_vector": round(priority_signal_vector, 6),
            "law_vector_value": round(law_v["value"], 6),
            "law_vector_strength": round(law_vector_strength, 6),
            "law_vector_sign_norm": round(law_vector_sign, 6),
        },
        "flow_context": {
            "flow_rate": round(flow_rate, 6),
            "ratio": {
                "priority": round(_safe_float(ratio.get("priority"), 0.0), 6),
                "novelty": round(novelty_ratio, 6),
                "repair": round(repair_ratio, 6),
            },
            "signal": {
                "decline_ratio": round(decline_ratio, 6),
                "density_balance": round(density_balance, 6),
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute insight steering profile.")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--concept-starmap-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--insight-priority-ranked-jsonl", default="no_stall/research/insight_priority_ranked.jsonl")
    parser.add_argument("--generated-insights-jsonl", default="no_stall/research/generated_insights.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/insight_steering_profile.json")
    args = parser.parse_args()

    flow_profile = _read_json(Path(args.insight_flow_profile_json))
    starmap = _read_json(Path(args.concept_starmap_json))
    drift_summary = _read_json(Path(args.law_drift_summary_json))
    priority_ranked = _read_jsonl(Path(args.insight_priority_ranked_jsonl))
    generated_insights = _read_jsonl(Path(args.generated_insights_jsonl))

    profile = build_steering_profile(
        flow_profile=flow_profile,
        starmap=starmap,
        drift_summary=drift_summary,
        priority_ranked=priority_ranked,
        generated_insights=generated_insights[-100:],
    )

    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"insight_steering_profile_json={out}")
    print(f"mode={profile.get('state', {}).get('mode', '')}")


if __name__ == "__main__":
    main()
