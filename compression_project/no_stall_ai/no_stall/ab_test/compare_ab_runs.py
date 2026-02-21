"""Compare two A/B replay JSONL runs and score improvement."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _is_rollback(row: Dict[str, Any]) -> bool:
    gate = row.get("quality_gate", {}) if isinstance(row.get("quality_gate"), dict) else {}
    return bool(gate.get("rollback", False) or row.get("rollback", False))


def _metrics(row: Dict[str, Any]) -> Dict[str, Any]:
    return row.get("metrics", {}) if isinstance(row.get("metrics"), dict) else {}


def extract_stats(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    rollback_flags = [_is_rollback(r) for r in records]
    reductions = [_safe_float(_metrics(r).get("cost_reduction_ratio"), 0.0) for r in records]
    quality_deltas = [_safe_float(_metrics(r).get("quality_delta"), 0.0) for r in records]
    causal_scores = [_safe_float(_metrics(r).get("causal_effect_score"), 0.0) for r in records]

    count = len(records)
    rollback_rate = (sum(1 for x in rollback_flags if x) / count) if count else 0.0

    return {
        "count": count,
        "rollback_rate": rollback_rate,
        "avg_cost_reduction_ratio": mean(reductions) if reductions else 0.0,
        "avg_quality_diff": mean(quality_deltas) if quality_deltas else 0.0,
        "avg_causal_effect_score": mean(causal_scores) if causal_scores else 0.0,
    }


def _task_id(row: Dict[str, Any], index: int) -> str:
    return str(row.get("task_id") or row.get("id") or f"idx_{index}")


def count_regression_cases(old_records: List[Dict[str, Any]], new_records: List[Dict[str, Any]]) -> int:
    old_by_id = {_task_id(r, i): r for i, r in enumerate(old_records)}
    new_by_id = {_task_id(r, i): r for i, r in enumerate(new_records)}

    common_ids = set(old_by_id.keys()) & set(new_by_id.keys())
    regressions = 0

    for tid in common_ids:
        old_row = old_by_id[tid]
        new_row = new_by_id[tid]

        old_rb = _is_rollback(old_row)
        new_rb = _is_rollback(new_row)
        old_q = _safe_float(_metrics(old_row).get("quality_delta"), 0.0)
        new_q = _safe_float(_metrics(new_row).get("quality_delta"), 0.0)

        became_rollback = (not old_rb) and new_rb
        quality_dropped = new_q < (old_q - 0.02)
        if became_rollback or quality_dropped:
            regressions += 1
    return regressions


def compare(old_stats: Dict[str, Any], new_stats: Dict[str, Any], regression_cases: int) -> Dict[str, Any]:
    rollback_improved = new_stats["rollback_rate"] < old_stats["rollback_rate"]
    cost_improved = new_stats["avg_cost_reduction_ratio"] > old_stats["avg_cost_reduction_ratio"]
    quality_ok = new_stats["avg_quality_diff"] >= (old_stats["avg_quality_diff"] - 0.02)
    causal_improved = new_stats["avg_causal_effect_score"] > old_stats["avg_causal_effect_score"]

    rollback_gain = old_stats["rollback_rate"] - new_stats["rollback_rate"]
    cost_gain = new_stats["avg_cost_reduction_ratio"] - old_stats["avg_cost_reduction_ratio"]
    quality_penalty = max(0.0, (old_stats["avg_quality_diff"] - 0.02) - new_stats["avg_quality_diff"])
    regression_penalty = min(1.0, regression_cases / max(1, new_stats["count"]))

    improvement_score = (
        (rollback_gain * 0.45)
        + (cost_gain * 0.45)
        - (quality_penalty * 0.30)
        - (regression_penalty * 0.20)
    )

    return {
        "rollback_improved": rollback_improved,
        "cost_improved": cost_improved,
        "quality_ok": quality_ok,
        "causal_improved": causal_improved,
        "regression_cases": regression_cases,
        "improvement_score": improvement_score,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compare two NoStall A/B replay JSONL runs.")
    parser.add_argument("--old", required=True, help="Previous ab_output.jsonl")
    parser.add_argument("--new", required=True, help="Current ab_output.jsonl")
    parser.add_argument("--out", default="no_stall/ab_test/compare_result.json", help="Output JSON path")
    return parser


def main() -> None:
    args = build_parser().parse_args()

    old_records = load_jsonl(Path(args.old))
    new_records = load_jsonl(Path(args.new))

    old_stats = extract_stats(old_records)
    new_stats = extract_stats(new_records)
    regression_cases = count_regression_cases(old_records, new_records)
    cmp = compare(old_stats, new_stats, regression_cases)

    result = {"old": old_stats, "new": new_stats, "compare": cmp}
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("=== A/B Comparison ===")
    print(f"旧 rollback: {old_stats['rollback_rate']:.3f} -> 新 {new_stats['rollback_rate']:.3f}")
    print(
        f"削減率      : {old_stats['avg_cost_reduction_ratio']:.3f} -> "
        f"新 {new_stats['avg_cost_reduction_ratio']:.3f}"
    )
    print(f"品質差分    : {old_stats['avg_quality_diff']:.3f} -> 新 {new_stats['avg_quality_diff']:.3f}")
    print(f"causal効果  : {old_stats['avg_causal_effect_score']:.3f} -> 新 {new_stats['avg_causal_effect_score']:.3f}")
    print("---")
    print(f"regression_cases: {cmp['regression_cases']}")
    print(f"改善スコア       : {cmp['improvement_score']:.3f}")
    print(f"rollback改善     : {cmp['rollback_improved']}")
    print(f"削減率改善       : {cmp['cost_improved']}")
    print(f"品質維持         : {cmp['quality_ok']}")
    print(f"causal改善       : {cmp['causal_improved']}")
    print(f"出力             : {out_path}")


if __name__ == "__main__":
    main()
