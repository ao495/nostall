"""Civilization Auto-Stabilizer engine (26th line)."""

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


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _clip_signed(v: float, limit: float = 0.5) -> float:
    return max(-limit, min(limit, v))


def _mode_from_phase(phase: str) -> str:
    if phase == "Recovery":
        return "RecoveryBoost"
    if phase == "Stabilize":
        return "Stabilize"
    if phase == "Growth":
        return "GrowthPush"
    if phase == "Peak":
        return "PeakTune"
    return "Stabilize"


def _repair_vector(mode: str) -> Dict[str, float]:
    if mode == "RecoveryBoost":
        vec = {
            "repair_boost": 0.40,
            "signal_boost": -0.10,
            "constraint_boost": -0.05,
            "delta_adjust": -0.05,
        }
    elif mode == "Stabilize":
        vec = {
            "repair_boost": 0.20,
            "signal_boost": 0.05,
            "constraint_boost": 0.02,
            "delta_adjust": 0.00,
        }
    elif mode == "GrowthPush":
        vec = {
            "repair_boost": -0.10,
            "signal_boost": 0.25,
            "constraint_boost": 0.10,
            "delta_adjust": 0.15,
        }
    else:  # PeakTune
        vec = {
            "repair_boost": -0.15,
            "signal_boost": 0.10,
            "constraint_boost": 0.25,
            "delta_adjust": -0.10,
        }
    return {k: round(_clip_signed(v), 4) for k, v in vec.items()}


def _expectation(mode: str) -> str:
    if mode == "RecoveryBoost":
        return "文明は再建フェーズ。DECLINE圧の低減と構造修復を優先します。"
    if mode == "Stabilize":
        return "文明は安定化段階。探索を微増し、Decline圧を軽減します。"
    if mode == "GrowthPush":
        return "文明は成長段階。探索強化とNovelty拡大に向かいます。"
    return "文明はピーク調整段階。精度向上と収束安定を進めます。"


def _select_concept_targets(starmap_summary: Dict[str, Any], limit: int = 10) -> List[str]:
    decline = starmap_summary.get("decline_clusters", [])
    growing = starmap_summary.get("growing_clusters", [])
    stable: List[Dict[str, Any]] = []
    all_nodes: List[Dict[str, Any]] = []
    for group in (decline, growing):
        if isinstance(group, list):
            for n in group:
                if isinstance(n, dict):
                    all_nodes.append(n)
    # Some summaries may not include stable list; synthesize from decline/growing fallbacks.
    if isinstance(starmap_summary.get("stable_clusters"), list):
        stable = [x for x in starmap_summary.get("stable_clusters", []) if isinstance(x, dict)]

    ordered: List[Dict[str, Any]] = []
    ordered.extend([x for x in decline if isinstance(x, dict)])
    ordered.extend(stable)
    ordered.extend([x for x in growing if isinstance(x, dict)])
    if not ordered:
        ordered = all_nodes

    out: List[str] = []
    seen = set()
    for node in ordered:
        cid = str(node.get("id", "")).strip()
        if not cid or cid in seen:
            continue
        seen.add(cid)
        out.append(cid)
        if len(out) >= limit:
            break
    return out


def _select_law_targets(drift_summary: Dict[str, Any], limit: int = 10) -> List[str]:
    laws = drift_summary.get("laws", {})
    if not isinstance(laws, dict):
        return []
    decline: List[str] = []
    stable: List[str] = []
    growing: List[str] = []
    for law_id, row in laws.items():
        if not isinstance(row, dict):
            continue
        status = str(row.get("current_status", "")).upper()
        lid = str(law_id).strip() or str(row.get("law_id", "")).strip()
        if not lid:
            continue
        if status == "DECLINE":
            decline.append(lid)
        elif status == "STABLE":
            stable.append(lid)
        elif status == "GROWING":
            growing.append(lid)
    ordered = decline + stable + growing
    if not ordered:
        ordered = [str(k) for k in laws.keys()]
    return ordered[:limit]


def build_stabilizer(
    ci_data: Dict[str, Any],
    flow_profile: Dict[str, Any],
    steering_profile: Dict[str, Any],
    priority_summary: Dict[str, Any],
    starmap_summary: Dict[str, Any],
    drift_summary: Dict[str, Any],
) -> Dict[str, Any]:
    ci = _safe_float(ci_data.get("ci"), 0.0)
    phase = str(ci_data.get("phase", "Recovery"))
    mode = _mode_from_phase(phase)
    vector = _repair_vector(mode)

    signal_block = flow_profile.get("signal", {}) if isinstance(flow_profile.get("signal"), dict) else {}
    ratio = flow_profile.get("ratio", {}) if isinstance(flow_profile.get("ratio"), dict) else {}
    decline_ratio = _safe_float(signal_block.get("decline_ratio"), _safe_float(starmap_summary.get("decline_ratio"), 0.0))
    growing_law_ratio = 0.0
    status_counts = drift_summary.get("status_counts", {}) if isinstance(drift_summary.get("status_counts"), dict) else {}
    if status_counts:
        total = sum(max(0.0, _safe_float(v, 0.0)) for v in status_counts.values())
        if total > 0:
            growing_law_ratio = _safe_float(status_counts.get("GROWING"), 0.0) / total

    direction = steering_profile.get("direction", {}) if isinstance(steering_profile.get("direction"), dict) else {}
    signal_strength = _safe_float(direction.get("signal_out"), _safe_float(direction.get("signal"), 0.0))
    constraint_strength = _safe_float(direction.get("constraint_out"), _safe_float(direction.get("constraint"), 0.0))
    delta_strength = _safe_float(direction.get("delta_out"), _safe_float(direction.get("delta"), 0.0))
    stability_score = _safe_float(
        steering_profile.get("stability_score"),
        0.6 * constraint_strength + 0.4 * (1.0 - delta_strength),
    )

    concept_targets = _select_concept_targets(starmap_summary, limit=10)
    law_targets = _select_law_targets(drift_summary, limit=10)

    reason = (
        f"phase={phase}, ci={ci:.4f}, decline_ratio={decline_ratio:.4f}, "
        f"growing_law_ratio={growing_law_ratio:.4f}"
    )

    profile = {
        "stabilizer_mode": mode,
        "repair_vector": vector,
        "concept_targets": concept_targets,
        "law_targets": law_targets,
        "reason": reason,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "state": {
            "ci": round(ci, 4),
            "phase": phase,
            "decline_ratio": round(decline_ratio, 4),
            "growing_law_ratio": round(growing_law_ratio, 4),
            "flow_ratio": {
                "priority": round(_safe_float(ratio.get("priority"), 0.0), 4),
                "novelty": round(_safe_float(ratio.get("novelty"), 0.0), 4),
                "repair": round(_safe_float(ratio.get("repair"), 0.0), 4),
            },
            "stability_score": round(stability_score, 4),
            "signal_strength": round(signal_strength, 4),
            "constraint_strength": round(constraint_strength, 4),
            "delta_strength": round(delta_strength, 4),
            "priority_avg": round(_safe_float(priority_summary.get("avg_priority"), 0.0), 4),
        },
    }
    return profile


def build_summary(profile: Dict[str, Any]) -> Dict[str, Any]:
    mode = str(profile.get("stabilizer_mode", "Stabilize"))
    state = profile.get("state", {}) if isinstance(profile.get("state"), dict) else {}
    vector = profile.get("repair_vector", {}) if isinstance(profile.get("repair_vector"), dict) else {}
    return {
        "mode": mode,
        "repair_target_count": len(profile.get("law_targets", []) or []),
        "concept_targets": len(profile.get("concept_targets", []) or []),
        "law_targets": len(profile.get("law_targets", []) or []),
        "ci_before": round(_safe_float(state.get("ci"), 0.0), 4),
        "expectation": _expectation(mode),
        "repair_vector": {
            "repair_boost": round(_safe_float(vector.get("repair_boost"), 0.0), 4),
            "signal_boost": round(_safe_float(vector.get("signal_boost"), 0.0), 4),
            "constraint_boost": round(_safe_float(vector.get("constraint_boost"), 0.0), 4),
            "delta_adjust": round(_safe_float(vector.get("delta_adjust"), 0.0), 4),
        },
        "timestamp": str(profile.get("timestamp", "")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compute Civilization Auto-Stabilizer profile.")
    parser.add_argument("--civilization-index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--insight-flow-profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--insight-steering-profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--insight-priority-summary-json", default="no_stall/research/insight_priority_summary.json")
    parser.add_argument("--concept-starmap-summary-json", default="no_stall/research/concept_starmap_summary.json")
    parser.add_argument("--law-drift-summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--output-profile-json", default="no_stall/research/civilization_stabilizer_profile.json")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_stabilizer_summary.json")
    args = parser.parse_args()

    ci_data = _read_json(Path(args.civilization_index_json))
    flow_profile = _read_json(Path(args.insight_flow_profile_json))
    steering_profile = _read_json(Path(args.insight_steering_profile_json))
    priority_summary = _read_json(Path(args.insight_priority_summary_json))
    starmap_summary = _read_json(Path(args.concept_starmap_summary_json))
    drift_summary = _read_json(Path(args.law_drift_summary_json))

    profile = build_stabilizer(
        ci_data=ci_data,
        flow_profile=flow_profile,
        steering_profile=steering_profile,
        priority_summary=priority_summary,
        starmap_summary=starmap_summary,
        drift_summary=drift_summary,
    )
    summary = build_summary(profile)

    out_profile = Path(args.output_profile_json)
    out_summary = Path(args.output_summary_json)
    out_profile.parent.mkdir(parents=True, exist_ok=True)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_profile.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_stabilizer_profile_json={out_profile}")
    print(f"civilization_stabilizer_summary_json={out_summary}")
    print(f"stabilizer_mode={summary.get('mode', '')}")


if __name__ == "__main__":
    main()
