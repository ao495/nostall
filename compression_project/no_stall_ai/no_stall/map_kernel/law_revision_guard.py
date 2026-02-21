from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

from .zero_api_core import run_zero_api_core

DEFAULT_KERNEL_STATE_PATH = Path("no_stall/map_kernel/map_kernel_state.json")
DEFAULT_ZERO_API_STATS_PATH = Path("no_stall/map_kernel/zero_api_daily_stats.json")
DEFAULT_CANDIDATES_PATH = Path("no_stall/map_kernel/kernel_revision_candidates.json")
DEFAULT_DECISION_PATH = Path("no_stall/map_kernel/kernel_revision_decision.json")

DEFAULT_THRESHOLDS = {
    "min_match_rate": 0.75,
    "min_top_divergence": 4,
    "min_avg_confidence": 0.55,
}


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _top_divergence_count(stats: Dict[str, Any]) -> int:
    div = stats.get("divergence_patterns", {})
    if not isinstance(div, dict) or not div:
        return 0
    return max(int(_safe_float(v, 0.0)) for v in div.values())


def _law_adjustment_items(candidates: Dict[str, Any]) -> Dict[str, float]:
    raw = candidates.get("fused_adjustments", {})
    if not raw or not isinstance(raw, (dict, list)):
        raw = candidates.get("law_adjustments", {})
    out: Dict[str, float] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            out[str(k)] = _safe_float(v, 0.0)
        return out
    if isinstance(raw, list):
        # Backward-compatible parsing for [{"name": "...", "delta": ...}]
        for r in raw:
            if not isinstance(r, dict):
                continue
            name = str(r.get("name", "")).strip()
            if not name:
                continue
            out[name] = _safe_float(r.get("delta"), 0.0)
    return out


def _raw_adjustment_items(candidates: Dict[str, Any], key: str) -> Dict[str, float]:
    raw = candidates.get(key, {})
    out: Dict[str, float] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            out[str(k)] = _safe_float(v, 0.0)
    return out


def _sign(v: float) -> int:
    if v > 0:
        return 1
    if v < 0:
        return -1
    return 0


def threshold_gate(
    stats: Dict[str, Any],
    thresholds: Dict[str, float] = DEFAULT_THRESHOLDS,
) -> Tuple[bool, str, Dict[str, float]]:
    match_rate = _safe_float(stats.get("match_rate"), 0.0)
    top_divergence = float(_top_divergence_count(stats))
    avg_confidence = _safe_float((stats.get("zero_api_summary") or {}).get("avg_confidence"), 0.0)

    observed = {
        "match_rate": match_rate,
        "top_divergence": top_divergence,
        "avg_confidence": avg_confidence,
    }
    if match_rate < thresholds["min_match_rate"]:
        return False, f"match_rate {match_rate:.4f} < {thresholds['min_match_rate']:.4f}", observed
    if top_divergence < thresholds["min_top_divergence"]:
        return False, f"top_divergence {top_divergence:.0f} < {thresholds['min_top_divergence']:.0f}", observed
    if avg_confidence < thresholds["min_avg_confidence"]:
        return False, f"avg_confidence {avg_confidence:.4f} < {thresholds['min_avg_confidence']:.4f}", observed
    return True, "threshold_pass", observed


def dry_run_simulation(kernel_state: Dict[str, Any], candidates: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
    simulated = json.loads(json.dumps(kernel_state))
    laws = simulated.get("laws", {}) if isinstance(simulated.get("laws"), dict) else {}

    adjustments = _law_adjustment_items(candidates)
    for name, delta in adjustments.items():
        law = laws.get(name)
        if not isinstance(law, dict):
            continue
        cur = _safe_float(law.get("weight"), 1.0)
        law["weight"] = max(0.0, min(2.0, cur + delta))

    zr = run_zero_api_core(simulated, {"context": "dry_run"})
    selection = zr.get("selection", {}) if isinstance(zr.get("selection"), dict) else {}
    predicted_mode = str(selection.get("next_mode", "")).strip()
    confidence = _safe_float(selection.get("confidence"), 0.0)

    constraints = simulated.get("constraints", {}) if isinstance(simulated.get("constraints"), dict) else {}
    forbidden = {str(x) for x in constraints.get("forbidden_modes", [])}
    if predicted_mode in forbidden:
        return False, f"predicted_mode '{predicted_mode}' is forbidden", {
            "predicted_mode": predicted_mode,
            "predicted_confidence": confidence,
        }
    if confidence < 0.30:
        return False, f"predicted_confidence {confidence:.4f} < 0.3000", {
            "predicted_mode": predicted_mode,
            "predicted_confidence": confidence,
        }
    return True, "dry_run_pass", {
        "predicted_mode": predicted_mode,
        "predicted_confidence": confidence,
    }


def sanity_filter(candidates: Dict[str, Any]) -> Tuple[bool, str]:
    adjustments = _law_adjustment_items(candidates)
    for name, delta in adjustments.items():
        if abs(delta) > 0.30:
            return False, f"delta too large: {name}={delta:.4f}"
    # Prevent contradictory pushes in one step.
    if adjustments.get("drift_correction_law", 0.0) > 0 and adjustments.get("explore_ratio", 0.0) > 0:
        return False, "drift_correction_law↑ and explore_ratio↑ are unsafe together"
    return True, "sanity_pass"


def fusion_guard(stats: Dict[str, Any], candidates: Dict[str, Any]) -> Tuple[bool, str]:
    avg_conf = _safe_float((stats.get("zero_api_summary") or {}).get("avg_confidence"), 0.0)
    role_adj = _raw_adjustment_items(candidates, "role_adjustments")
    zero_adj = _raw_adjustment_items(candidates, "law_adjustments")

    for law, rv in role_adj.items():
        if abs(rv) > 0.15 and avg_conf < 0.60:
            return False, f"strong_role_adjustment_requires_confidence: {law}={rv:.4f}, conf={avg_conf:.4f}"
        zv = _safe_float(zero_adj.get(law), 0.0)
        if _sign(zv) != 0 and _sign(rv) != 0 and _sign(zv) != _sign(rv):
            return False, f"sign_conflict: {law} zero={zv:.4f} role={rv:.4f}"
    return True, "fusion_pass"


def build_revision_decision(
    *,
    kernel_state_path: Path | None = None,
    stats_path: Path | None = None,
    candidates_path: Path | None = None,
    output_path: Path | None = None,
    thresholds: Dict[str, float] | None = None,
) -> Dict[str, Any]:
    state = _read_json(kernel_state_path or DEFAULT_KERNEL_STATE_PATH)
    stats = _read_json(stats_path or DEFAULT_ZERO_API_STATS_PATH)
    candidates = _read_json(candidates_path or DEFAULT_CANDIDATES_PATH)
    th = thresholds or DEFAULT_THRESHOLDS

    ok, reason, observed = threshold_gate(stats, thresholds=th)
    if not ok:
        payload = {
            "decision": "reject",
            "reason": reason,
            "stage": "threshold_gate",
            "thresholds": th,
            "observed": observed,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        out = output_path or DEFAULT_DECISION_PATH
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return payload

    ok, reason = fusion_guard(stats, candidates)
    if not ok:
        payload = {
            "decision": "hold",
            "reason": reason,
            "stage": "fusion_guard",
            "thresholds": th,
            "observed": observed,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        out = output_path or DEFAULT_DECISION_PATH
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return payload

    ok, reason, dry = dry_run_simulation(state, candidates)
    if not ok:
        payload = {
            "decision": "hold",
            "reason": reason,
            "stage": "dry_run_simulation",
            "thresholds": th,
            "observed": observed,
            "dry_run": dry,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        out = output_path or DEFAULT_DECISION_PATH
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return payload

    ok, reason = sanity_filter(candidates)
    if not ok:
        payload = {
            "decision": "hold",
            "reason": reason,
            "stage": "sanity_filter",
            "thresholds": th,
            "observed": observed,
            "dry_run": dry,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        out = output_path or DEFAULT_DECISION_PATH
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return payload

    payload = {
        "decision": "approve",
        "reason": "all_checks_passed",
        "stage": "final_approval",
        "thresholds": th,
        "observed": observed,
        "dry_run": dry,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    out = output_path or DEFAULT_DECISION_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Build C8 guard decision for kernel auto-revision.")
    parser.add_argument("--kernel-state-path", default=str(DEFAULT_KERNEL_STATE_PATH))
    parser.add_argument("--stats-path", default=str(DEFAULT_ZERO_API_STATS_PATH))
    parser.add_argument("--candidates-path", default=str(DEFAULT_CANDIDATES_PATH))
    parser.add_argument("--output-json", default=str(DEFAULT_DECISION_PATH))
    args = parser.parse_args()
    payload = build_revision_decision(
        kernel_state_path=Path(args.kernel_state_path),
        stats_path=Path(args.stats_path),
        candidates_path=Path(args.candidates_path),
        output_path=Path(args.output_json),
    )
    print(f"kernel_revision_decision={args.output_json}")
    print(f"decision={payload.get('decision', '')}")


if __name__ == "__main__":
    main()
