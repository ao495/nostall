"""Civilization Index engine (25th line)."""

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


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def _compute_stability(steering: Dict[str, Any]) -> float:
    explicit = steering.get("stability_score")
    if explicit is not None:
        return _clamp01(_safe_float(explicit, 0.0))
    direction = steering.get("direction", {}) if isinstance(steering.get("direction"), dict) else {}
    constraint = _safe_float(direction.get("constraint"), 0.0)
    delta = _safe_float(direction.get("delta"), 0.0)
    # Fallback: strong constraint + lower delta implies higher stability.
    return _clamp01(0.6 * constraint + 0.4 * (1.0 - delta))


def _compute_diversity(starmap_summary: Dict[str, Any]) -> float:
    explicit = starmap_summary.get("cluster_diversity")
    if explicit is not None:
        return _clamp01(_safe_float(explicit, 0.0))
    status_counts = (
        starmap_summary.get("status_counts", {})
        if isinstance(starmap_summary.get("status_counts"), dict)
        else {}
    )
    total = sum(max(0.0, _safe_float(v, 0.0)) for v in status_counts.values())
    if total <= 0:
        return 0.0
    active_statuses = sum(1 for v in status_counts.values() if _safe_float(v, 0.0) > 0)
    return _clamp01(active_statuses / 5.0)


def _compute_priority_strength(priority_summary: Dict[str, Any]) -> float:
    explicit = priority_summary.get("top3_avg_score")
    if explicit is not None:
        return _clamp01(_safe_float(explicit, 0.0))
    top_insights = priority_summary.get("top_insights", [])
    if not isinstance(top_insights, list) or not top_insights:
        return _clamp01(_safe_float(priority_summary.get("avg_priority"), 0.0))
    top3 = top_insights[:3]
    vals = [_safe_float(x.get("priority"), 0.0) for x in top3 if isinstance(x, dict)]
    if not vals:
        return _clamp01(_safe_float(priority_summary.get("avg_priority"), 0.0))
    return _clamp01(sum(vals) / len(vals))


def _compute_growth_rate(drift_summary: Dict[str, Any]) -> float:
    growing_count = _safe_float(drift_summary.get("growing_count"), -1.0)
    total_laws = _safe_float(drift_summary.get("total_laws"), -1.0)
    if growing_count >= 0 and total_laws > 0:
        return _clamp01(growing_count / total_laws)
    status_counts = (
        drift_summary.get("status_counts", {})
        if isinstance(drift_summary.get("status_counts"), dict)
        else {}
    )
    if status_counts:
        g = _safe_float(status_counts.get("GROWING"), 0.0)
        t = sum(max(0.0, _safe_float(v, 0.0)) for v in status_counts.values())
        if t > 0:
            return _clamp01(g / t)
    laws = drift_summary.get("laws", {})
    if isinstance(laws, dict) and laws:
        g = sum(1 for law in laws.values() if isinstance(law, dict) and str(law.get("current_status", "")) == "GROWING")
        return _clamp01(g / len(laws))
    return 0.0


def _compute_decline_pressure(starmap_summary: Dict[str, Any]) -> float:
    explicit = starmap_summary.get("decline_ratio")
    if explicit is not None:
        return _clamp01(_safe_float(explicit, 0.0))
    status_counts = (
        starmap_summary.get("status_counts", {})
        if isinstance(starmap_summary.get("status_counts"), dict)
        else {}
    )
    if not status_counts:
        return 0.0
    decline = _safe_float(status_counts.get("DECLINE"), 0.0) + _safe_float(status_counts.get("RETIRED"), 0.0)
    total = sum(max(0.0, _safe_float(v, 0.0)) for v in status_counts.values())
    if total <= 0:
        return 0.0
    return _clamp01(decline / total)


def _compute_novelty_rate(flow_profile: Dict[str, Any]) -> float:
    ratio = flow_profile.get("ratio", {}) if isinstance(flow_profile.get("ratio"), dict) else {}
    return _clamp01(_safe_float(ratio.get("novelty"), 0.0))


def _compute_flow_efficiency(flow_profile: Dict[str, Any]) -> float:
    return _clamp01(_safe_float(flow_profile.get("flow_rate"), 0.0))


def _phase(ci: float) -> str:
    if ci < 0.20:
        return "Recovery"
    if ci < 0.40:
        return "Stabilize"
    if ci < 0.60:
        return "Growth"
    if ci < 0.80:
        return "Peak"
    return "Convergence"


def build_ci_payload(
    flow_profile: Dict[str, Any],
    steering_profile: Dict[str, Any],
    priority_summary: Dict[str, Any],
    starmap_summary: Dict[str, Any],
    drift_summary: Dict[str, Any],
    strength_rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    growth_rate = _compute_growth_rate(drift_summary)
    stability = _compute_stability(steering_profile)
    diversity = _compute_diversity(starmap_summary)
    priority_strength = _compute_priority_strength(priority_summary)
    flow_efficiency = _compute_flow_efficiency(flow_profile)
    novelty_rate = _compute_novelty_rate(flow_profile)
    decline_pressure = _compute_decline_pressure(starmap_summary)

    ci = (
        0.22 * growth_rate
        + 0.20 * stability
        + 0.16 * diversity
        + 0.14 * priority_strength
        + 0.12 * flow_efficiency
        + 0.10 * novelty_rate
        + 0.06 * (1.0 - decline_pressure)
    )
    ci = _clamp01(ci)
    phase = _phase(ci)
    ts = datetime.now(timezone.utc).isoformat()

    return {
        "ci": round(ci, 4),
        "phase": phase,
        "metrics": {
            "growth_rate": round(growth_rate, 4),
            "stability": round(stability, 4),
            "diversity": round(diversity, 4),
            "priority_strength": round(priority_strength, 4),
            "flow_efficiency": round(flow_efficiency, 4),
            "novelty_rate": round(novelty_rate, 4),
            "decline_pressure": round(decline_pressure, 4),
        },
        "timestamp": ts,
        "source_counts": {
            "strength_rows": len(strength_rows),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute Civilization Index.")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--insight-priority-summary-json", default="no_stall/research/insight_priority_summary.json")
    parser.add_argument("--concept-starmap-summary-json", default="no_stall/research/concept_starmap_summary.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--insight-law-strength-jsonl", default="no_stall/research/insight_law_strength.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_index_history.jsonl")
    args = parser.parse_args()

    flow_profile = _read_json(Path(args.insight_flow_profile_json))
    steering_profile = _read_json(Path(args.insight_steering_profile_json))
    priority_summary = _read_json(Path(args.insight_priority_summary_json))
    starmap_summary = _read_json(Path(args.concept_starmap_summary_json))
    drift_summary = _read_json(Path(args.law_drift_summary_json))
    strength_rows = _read_jsonl(Path(args.insight_law_strength_jsonl))

    payload = build_ci_payload(
        flow_profile=flow_profile,
        steering_profile=steering_profile,
        priority_summary=priority_summary,
        starmap_summary=starmap_summary,
        drift_summary=drift_summary,
        strength_rows=strength_rows,
    )

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    history_path = Path(args.history_jsonl)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(payload, ensure_ascii=False) + "\n")

    print(f"civilization_index_json={out_json}")
    print(f"civilization_phase={payload['phase']}")
    print(f"civilization_ci={payload['ci']:.4f}")


if __name__ == "__main__":
    main()
