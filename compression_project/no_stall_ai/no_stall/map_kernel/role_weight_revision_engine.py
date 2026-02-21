from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from .map_kernel_state_manager import DEFAULT_STATE_PATH, load_state


DEFAULT_ROLE_IMPACT_PATH = Path("no_stall/map_kernel/mini_role_impact_data.json")
DEFAULT_OUTPUT_PATH = Path("no_stall/map_kernel/kernel_role_weight_adjustments.json")


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return obj if isinstance(obj, dict) else {}


def build_role_weight_adjustments(
    *,
    role_impact_path: Path | None = None,
    state_path: Path | None = None,
    output_path: Path | None = None,
) -> Dict[str, Any]:
    impact = _read_json(role_impact_path or DEFAULT_ROLE_IMPACT_PATH)
    state = load_state(state_path or DEFAULT_STATE_PATH)
    out_path = output_path or DEFAULT_OUTPUT_PATH
    out_path.parent.mkdir(parents=True, exist_ok=True)

    summary = impact.get("role_summary", {}) if isinstance(impact.get("role_summary"), dict) else {}
    e = summary.get("explorer", {}) if isinstance(summary.get("explorer"), dict) else {}
    s = summary.get("stabilizer", {}) if isinstance(summary.get("stabilizer"), dict) else {}
    v = summary.get("evaluator", {}) if isinstance(summary.get("evaluator"), dict) else {}

    e_count = _safe_float(e.get("count"), 0.0)
    s_count = _safe_float(s.get("count"), 0.0)
    v_count = _safe_float(v.get("count"), 0.0)
    total = max(1.0, e_count + s_count + v_count)
    e_ratio = e_count / total
    s_ratio = s_count / total
    v_ratio = v_count / total

    s_drift_score = 1.0 - _clip(_safe_float(s.get("avg_drift"), 1.0), 0.0, 1.0)
    v_eval_score = _clip(_safe_float(v.get("match_rate"), 0.0), 0.0, 1.0)
    e_drift_score = 1.0 - _clip(_safe_float(e.get("avg_drift"), 1.0), 0.0, 1.0)

    # B4-MVP: small safe deltas.
    explorer_adjustments = {
        "mode_selection_law": round(_clip(0.01 * e_ratio, 0.0, 0.20), 6),
        "explore_ratio_delta": round(_clip(0.01 * e_drift_score, -0.20, 0.20), 6),
    }
    stabilizer_adjustments = {
        "drift_correction_law": round(_clip(0.015 * s_ratio, 0.0, 0.20), 6),
        "consistency_law": round(_clip(0.01 * s_drift_score, 0.0, 0.20), 6),
    }
    evaluator_adjustments = {
        "consistency_law": round(_clip(0.015 * v_eval_score, 0.0, 0.20), 6),
        "law_update_interval_delta": round(_clip(-0.2 * v_eval_score, -2.0, 2.0), 6),
        "mode_selection_law": round(_clip(0.005 * v_eval_score, 0.0, 0.20), 6),
    }

    law_adjustments = {
        "drift_correction_law": round(stabilizer_adjustments["drift_correction_law"], 6),
        "consistency_law": round(
            stabilizer_adjustments["consistency_law"] + evaluator_adjustments["consistency_law"], 6
        ),
        "mode_selection_law": round(
            explorer_adjustments["mode_selection_law"] + evaluator_adjustments["mode_selection_law"], 6
        ),
    }

    # Optional preview only (no state mutation here).
    laws = state.get("laws", {}) if isinstance(state.get("laws"), dict) else {}
    preview = {}
    for law, delta in law_adjustments.items():
        cur = _safe_float((laws.get(law) or {}).get("weight"), 1.0)
        preview[law] = round(_clip(cur + _safe_float(delta), 0.0, 2.0), 6)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "role_ratios": {
            "explorer": round(e_ratio, 6),
            "stabilizer": round(s_ratio, 6),
            "evaluator": round(v_ratio, 6),
        },
        "role_adjustments": {
            "explorer": explorer_adjustments,
            "stabilizer": stabilizer_adjustments,
            "evaluator": evaluator_adjustments,
        },
        "law_adjustments": law_adjustments,
        "preview_law_weights": preview,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--role-impact-json", default=str(DEFAULT_ROLE_IMPACT_PATH))
    p.add_argument("--state-path", default=str(DEFAULT_STATE_PATH))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_PATH))
    args = p.parse_args()
    payload = build_role_weight_adjustments(
        role_impact_path=Path(args.role_impact_json),
        state_path=Path(args.state_path),
        output_path=Path(args.output_json),
    )
    print(f"kernel_role_weight_adjustments={args.output_json}")
    print(f"law_adjustments={payload.get('law_adjustments', {})}")


if __name__ == "__main__":
    main()

