from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .map_kernel_state_manager import DEFAULT_STATE_PATH, load_state

DEFAULT_ZERO_API_STATS_PATH = Path("no_stall/map_kernel/zero_api_daily_stats.json")
DEFAULT_REVISION_CANDIDATES_PATH = Path("no_stall/map_kernel/kernel_revision_candidates.json")
DEFAULT_ROLE_WEIGHT_ADJUSTMENTS_PATH = Path("no_stall/map_kernel/kernel_role_weight_adjustments.json")


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _parse_pattern(pattern: str) -> Tuple[str, str]:
    if "→" in pattern:
        a, b = pattern.split("→", 1)
        return a.strip(), b.strip()
    if "->" in pattern:
        a, b = pattern.split("->", 1)
        return a.strip(), b.strip()
    return "other", "other"


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _rank_patterns(divergence_patterns: Dict[str, Any]) -> List[Tuple[str, int]]:
    ranked: List[Tuple[str, int]] = []
    for k, v in divergence_patterns.items():
        ranked.append((str(k), _safe_int(v)))
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked


def _exploration_signal(stats: Dict[str, Any], ranked: List[Tuple[str, int]], total: int) -> float:
    """Estimate explorer-side novelty signal from divergence heatmap/patterns."""
    heatmap = stats.get("divergence_heatmap", {})
    signal = 0.0
    if isinstance(heatmap, dict):
        explore_row = heatmap.get("exploration", {})
        if isinstance(explore_row, dict):
            explore_to_stable = _safe_int(explore_row.get("stabilize"), 0) + _safe_int(
                explore_row.get("converge"), 0
            )
            signal += min(1.0, explore_to_stable / max(1, total))
    if ranked:
        top = ranked[0][0]
        km, zm = _parse_pattern(top)
        if km == "exploration" and zm in {"stabilize", "converge", "grow"}:
            signal += 0.15
    return max(0.0, min(1.0, signal))


def _build_rule_adjustments(
    *,
    rules: List[Dict[str, Any]],
    mode_push: Dict[str, float],
    max_rules: int = 3,
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for r in rules:
        if not isinstance(r, dict):
            continue
        rid = str(r.get("id", "")).strip()
        then = r.get("then", {})
        mode = str((then or {}).get("next_mode", "")).strip()
        if not rid or not mode:
            continue
        signal = _safe_float(mode_push.get(mode), 0.0)
        if abs(signal) < 1e-6:
            continue
        suggested_change = "increase_weight" if signal > 0 else "reduce_weight"
        confidence = max(0.5, min(0.95, 0.5 + abs(signal)))
        out.append(
            {
                "rule_id": rid,
                "suggested_change": suggested_change,
                "confidence": round(confidence, 6),
                "signal": round(signal, 6),
            }
        )
    out.sort(key=lambda x: x["confidence"], reverse=True)
    return out[:max_rules]


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _fuse_adjustments(
    zero_api_adjustments: Dict[str, float],
    role_adjustments: Dict[str, float],
    *,
    alpha: float,
    clamp: float,
) -> Dict[str, float]:
    out: Dict[str, float] = {}
    keys = set(zero_api_adjustments.keys()) | set(role_adjustments.keys())
    for k in keys:
        za = _safe_float(zero_api_adjustments.get(k), 0.0)
        ra = _safe_float(role_adjustments.get(k), 0.0)
        fused = za + ra * alpha
        out[k] = round(_clip(fused, -clamp, clamp), 6)
    return out


def build_revision_candidates(
    *,
    zero_api_stats_path: Path | None = None,
    state_path: Path | None = None,
    role_weight_adjustments_path: Path | None = None,
    output_path: Path | None = None,
) -> Dict[str, Any]:
    stats = _read_json(zero_api_stats_path or DEFAULT_ZERO_API_STATS_PATH)
    state = load_state(state_path or DEFAULT_STATE_PATH)
    role_weight = _read_json(role_weight_adjustments_path or DEFAULT_ROLE_WEIGHT_ADJUSTMENTS_PATH)

    date = str(stats.get("date") or datetime.now(timezone.utc).date().isoformat())
    total = _safe_int(stats.get("total"), 0)
    match = _safe_int(stats.get("match"), 0)
    mismatch = max(0, total - match)
    match_rate = _safe_float(stats.get("match_rate"), 0.0)
    divergence_patterns = stats.get("divergence_patterns", {})
    divergence_patterns = divergence_patterns if isinstance(divergence_patterns, dict) else {}
    ranked = _rank_patterns(divergence_patterns)

    top_kernel_misfires = [k for k, _ in ranked[:3]]
    top_zero_api_misfires = [f"{b}→{a}" for a, b in map(_parse_pattern, top_kernel_misfires)]

    avg_confidence = _safe_float((stats.get("zero_api_summary") or {}).get("avg_confidence"), 0.0)
    exploration_signal = _exploration_signal(stats, ranked, total)
    novelty_bonus = min(0.10, exploration_signal * 0.30)

    signal_drift = 0
    signal_consistency = 0
    for pat, cnt in ranked:
        kernel_mode, zero_mode = _parse_pattern(pat)
        if kernel_mode in {"grow", "exploration"} and zero_mode in {"stabilize", "converge"}:
            signal_drift += cnt
        if kernel_mode == "stabilize" and zero_mode in {"exploration", "grow"}:
            signal_consistency += cnt

    law_adjustments = {
        "drift_correction_law": round(min(0.08, 0.01 + 0.002 * signal_drift), 6) if signal_drift > 0 else 0.0,
        "consistency_law": round(-min(0.06, 0.004 * signal_consistency), 6),
        "mode_selection_law": round(min(0.06, 0.0015 * mismatch + (0.02 if match_rate < 0.75 else 0.0)), 6),
    }
    role_adjustments_raw = role_weight.get("law_adjustments", {}) if isinstance(role_weight, dict) else {}
    role_adjustments: Dict[str, float] = {}
    if isinstance(role_adjustments_raw, dict):
        for k, v in role_adjustments_raw.items():
            role_adjustments[str(k)] = round(_safe_float(v), 6)
    fusion_alpha = 0.5
    fusion_clamp = 0.20
    fused_adjustments = _fuse_adjustments(
        law_adjustments,
        role_adjustments,
        alpha=fusion_alpha,
        clamp=fusion_clamp,
    )

    mode_push: Dict[str, float] = {}
    for pat, cnt in ranked[:8]:
        kernel_mode, zero_mode = _parse_pattern(pat)
        strength = min(0.35, cnt / max(1, total))
        mode_push[kernel_mode] = mode_push.get(kernel_mode, 0.0) - strength
        mode_push[zero_mode] = mode_push.get(zero_mode, 0.0) + strength

    rules = state.get("rules", [])
    rules = rules if isinstance(rules, list) else []
    rule_adjustments = _build_rule_adjustments(rules=rules, mode_push=mode_push, max_rules=3)

    zero_api_overrides = 0
    kernel_hard_correct = 0
    for pat, cnt in ranked:
        km, zm = _parse_pattern(pat)
        if km in {"stabilize", "converge"} and zm in {"exploration", "grow"}:
            kernel_hard_correct += cnt
        elif km in {"exploration", "grow"} and zm in {"stabilize", "converge"}:
            zero_api_overrides += cnt

    if zero_api_overrides == 0:
        zero_api_overrides = mismatch

    payload = {
        "date": date,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "law_adjustments": law_adjustments,
        "role_adjustments": role_adjustments,
        "fused_adjustments": fused_adjustments,
        "fusion_metadata": {
            "alpha": fusion_alpha,
            "clamp": fusion_clamp,
        },
        "rule_adjustments": rule_adjustments,
        "exploration_signal": round(exploration_signal, 6),
        "novelty_bonus": round(novelty_bonus, 6),
        "divergence_signals": {
            "top_kernel_misfires": top_kernel_misfires,
            "top_zero_api_misfires": top_zero_api_misfires,
            "zero_api_overrides": int(zero_api_overrides),
            "kernel_hard_correct": int(kernel_hard_correct),
        },
        "context": {
            "total": total,
            "match": match,
            "match_rate": round(match_rate, 6),
            "zero_api_avg_confidence": round(avg_confidence, 6),
            "fusion_context": {
                "zero_api_match_rate": round(match_rate, 6),
                "reason": "role/zero-api fusion",
            },
            "role_mapping": {
                "exploration_signal": round(exploration_signal, 6),
                "novelty_bonus": round(novelty_bonus, 6),
            },
        },
    }

    out = output_path or DEFAULT_REVISION_CANDIDATES_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Build kernel auto-revision candidates from Zero-API divergence.")
    parser.add_argument("--zero-api-stats", default=str(DEFAULT_ZERO_API_STATS_PATH))
    parser.add_argument("--state-path", default=str(DEFAULT_STATE_PATH))
    parser.add_argument("--role-weight-adjustments", default=str(DEFAULT_ROLE_WEIGHT_ADJUSTMENTS_PATH))
    parser.add_argument("--output-json", default=str(DEFAULT_REVISION_CANDIDATES_PATH))
    args = parser.parse_args()
    payload = build_revision_candidates(
        zero_api_stats_path=Path(args.zero_api_stats),
        state_path=Path(args.state_path),
        role_weight_adjustments_path=Path(args.role_weight_adjustments),
        output_path=Path(args.output_json),
    )
    print(f"kernel_revision_candidates={args.output_json}")
    print(f"date={payload.get('date','')}")


if __name__ == "__main__":
    main()
