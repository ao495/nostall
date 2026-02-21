"""Tune lineage_factor from lineage effect report (read-only inputs, config output)."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _mean(vals: List[float], default: float = 0.0) -> float:
    if not vals:
        return default
    return sum(vals) / len(vals)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def tune_factor(
    effect_report: Dict[str, Any],
    current_factor: float,
    k: float,
    min_factor: float,
    max_factor: float,
    max_effect_threshold: float,
) -> Dict[str, Any]:
    rows = effect_report.get("rows", [])
    if not isinstance(rows, list):
        rows = []

    shift_values = [_safe_float(r.get("rank_after"), 0.0) - _safe_float(r.get("rank_before"), 0.0) for r in rows]
    effect_values = [_safe_float(r.get("lineage_effect_estimate"), 0.0) for r in rows]
    if not effect_values:
        # fallback estimate when compare script wasn't called with --lineage-factor
        effect_values = [
            _safe_float(r.get("delta"), 0.0) for r in rows if abs(_safe_float(r.get("lineage_score"), 0.0)) > 0
        ]

    shift_mean = _mean(shift_values, 0.0)
    effect_mean = _mean(effect_values, 0.0)
    stability_term = math.exp(-abs(effect_mean))
    next_factor = current_factor * (1.0 + k * shift_mean * stability_term)
    next_factor = _clamp(next_factor, min_factor, max_factor)

    if abs(effect_mean) > max_effect_threshold:
        reason = "effect_too_strong, damping applied"
        next_factor = min(next_factor, current_factor)
    elif shift_mean < 0:
        reason = "under-influence, slight boost recommended"
    elif shift_mean > 0:
        reason = "over-influence, slight reduction recommended"
    else:
        reason = "stable, keep current factor"

    return {
        "timestamp": _iso_now(),
        "current": round(current_factor, 6),
        "next": round(next_factor, 6),
        "shift_mean": round(shift_mean, 6),
        "effect_mean": round(effect_mean, 6),
        "k": round(k, 6),
        "stability_term": round(stability_term, 6),
        "min_factor": round(min_factor, 6),
        "max_factor": round(max_factor, 6),
        "max_effect_threshold": round(max_effect_threshold, 6),
        "rows_used": len(rows),
        "reason": reason,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Tune lineage_factor from lineage effect report.")
    parser.add_argument(
        "--effect-report",
        default="no_stall/research/lineage_effect_report.json",
        help="compare_lineage_effect output JSON",
    )
    parser.add_argument(
        "--current-config",
        default="no_stall/config/driver_lineage_config.json",
        help="current lineage config JSON",
    )
    parser.add_argument(
        "--out-config",
        default="no_stall/config/driver_lineage_config.json",
        help="output config JSON",
    )
    parser.add_argument(
        "--out-summary",
        default="no_stall/research/lineage_factor_next.json",
        help="tuning summary JSON",
    )
    parser.add_argument("--k", type=float, default=0.1)
    parser.add_argument("--min-factor", type=float, default=0.0)
    parser.add_argument("--max-factor", type=float, default=0.2)
    parser.add_argument("--max-effect-threshold", type=float, default=0.03)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    effect_report = _read_json(Path(args.effect_report))
    current_cfg = _read_json(Path(args.current_config))
    current_factor = _safe_float(current_cfg.get("lineage_factor"), 0.05)

    summary = tune_factor(
        effect_report=effect_report,
        current_factor=current_factor,
        k=float(args.k),
        min_factor=float(args.min_factor),
        max_factor=float(args.max_factor),
        max_effect_threshold=float(args.max_effect_threshold),
    )

    out_cfg = {
        "lineage_factor": summary["next"],
        "updated_utc": summary["timestamp"],
        "source": "lineage_factor_tuner",
        "tuning": {
            "current": summary["current"],
            "shift_mean": summary["shift_mean"],
            "effect_mean": summary["effect_mean"],
            "k": summary["k"],
            "stability_term": summary["stability_term"],
            "reason": summary["reason"],
        },
    }

    out_config_path = Path(args.out_config)
    out_config_path.parent.mkdir(parents=True, exist_ok=True)
    out_config_path.write_text(json.dumps(out_cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_summary_path = Path(args.out_summary)
    out_summary_path.parent.mkdir(parents=True, exist_ok=True)
    out_summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"lineage_factor_current={summary['current']}")
    print(f"lineage_factor_next={summary['next']}")
    print(f"summary={out_summary_path}")
    print(f"config={out_config_path}")


if __name__ == "__main__":
    main()
