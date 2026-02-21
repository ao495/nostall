"""Auto-update next law candidate from A/B replay output."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from copy import deepcopy
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List


def _safe_float(value: Any, default: float) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp(value: float, min_value: float = 0.0, max_value: float = 1.0) -> float:
    return max(min_value, min(max_value, value))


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


def load_previous_rule(path: Path) -> Dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def smooth(old_value: float | None, new_value: float, factor: float = 0.3) -> float:
    if old_value is None:
        return _clamp(new_value)
    return _clamp((_safe_float(old_value, new_value) * (1.0 - factor)) + (new_value * factor))


def _extract_intent(row: Dict[str, Any]) -> str:
    routing = row.get("routing", {}) if isinstance(row.get("routing"), dict) else {}
    checks = routing.get("rule_checks", {}) if isinstance(routing.get("rule_checks"), dict) else {}
    return str(checks.get("intent") or row.get("intent_type") or row.get("intent") or "unknown")


def _extract_density(row: Dict[str, Any]) -> float | None:
    routing = row.get("routing", {}) if isinstance(row.get("routing"), dict) else {}
    checks = routing.get("rule_checks", {}) if isinstance(routing.get("rule_checks"), dict) else {}
    density = checks.get("context_density")
    if density is None:
        density = row.get("context_density")
    if density is None:
        return None
    return _clamp(_safe_float(density, 0.0))


def _is_rollback(row: Dict[str, Any]) -> bool:
    gate = row.get("quality_gate", {}) if isinstance(row.get("quality_gate"), dict) else {}
    return bool(gate.get("rollback", False) or row.get("rollback", False))


def _is_internal_candidate(row: Dict[str, Any]) -> bool:
    routing = row.get("routing", {}) if isinstance(row.get("routing"), dict) else {}
    candidate_route = routing.get("candidate_route")
    if candidate_route == "internal":
        return True
    checks = routing.get("rule_checks", {}) if isinstance(routing.get("rule_checks"), dict) else {}
    return bool(checks.get("matched", False))


def _metric(row: Dict[str, Any], key: str) -> float | None:
    metrics = row.get("metrics", {}) if isinstance(row.get("metrics"), dict) else {}
    value = metrics.get(key, row.get(key))
    if value is None:
        return None
    return _clamp(_safe_float(value, 0.0))


def estimate_intents(rows: List[Dict[str, Any]], keep_top_k: int = 2) -> List[str]:
    target_rows = [r for r in rows if _is_internal_candidate(r)]
    if not target_rows:
        target_rows = rows

    success_count: Dict[str, int] = defaultdict(int)
    fail_count: Dict[str, int] = defaultdict(int)

    for row in target_rows:
        intent = _extract_intent(row)
        if _is_rollback(row):
            fail_count[intent] += 1
        else:
            success_count[intent] += 1

    if not success_count:
        return ["lookup", "classification"]

    scored = []
    for intent, succ in success_count.items():
        fail = fail_count.get(intent, 0)
        score = succ - fail
        scored.append((intent, score, succ))
    scored.sort(key=lambda item: (item[1], item[2]), reverse=True)

    selected = [intent for intent, _, _ in scored[:keep_top_k]]
    return selected or ["lookup", "classification"]


def estimate_density_min(rows: List[Dict[str, Any]]) -> float:
    target_rows = [r for r in rows if _is_internal_candidate(r)]
    if not target_rows:
        target_rows = rows
    success_density = [_extract_density(r) for r in target_rows if not _is_rollback(r)]
    success_density = [x for x in success_density if x is not None]
    if not success_density:
        return 0.60
    return _clamp(mean(success_density) - 0.05)


def estimate_threshold(rows: List[Dict[str, Any]], metric_key: str, fallback: float) -> float:
    target_rows = [r for r in rows if _is_internal_candidate(r)]
    if not target_rows:
        target_rows = rows
    success_vals = [_metric(r, metric_key) for r in target_rows if not _is_rollback(r)]
    rollback_vals = [_metric(r, metric_key) for r in target_rows if _is_rollback(r)]
    success_vals = [x for x in success_vals if x is not None]
    rollback_vals = [x for x in rollback_vals if x is not None]

    if not success_vals:
        return fallback

    threshold = mean(success_vals) - 0.05
    if len(target_rows) > 0 and len(rollback_vals) / len(target_rows) > 0.30:
        threshold += 0.05
    return _clamp(threshold)


def estimate_difficulty_max(rows: List[Dict[str, Any]]) -> float:
    target_rows = [r for r in rows if _is_internal_candidate(r)]
    if not target_rows:
        target_rows = rows
    success_vals = [_metric(r, "semantic_difficulty") for r in target_rows if not _is_rollback(r)]
    rollback_vals = [_metric(r, "semantic_difficulty") for r in target_rows if _is_rollback(r)]
    success_vals = [x for x in success_vals if x is not None]
    rollback_vals = [x for x in rollback_vals if x is not None]
    if not success_vals:
        return 0.85
    bound = mean(success_vals) + 0.05
    if rollback_vals and mean(rollback_vals) > mean(success_vals):
        bound -= 0.03
    return _clamp(bound)


def estimate_redundancy_min(rows: List[Dict[str, Any]]) -> float:
    target_rows = [r for r in rows if _is_internal_candidate(r)]
    if not target_rows:
        target_rows = rows
    success_vals = [_metric(r, "context_redundancy") for r in target_rows if not _is_rollback(r)]
    rollback_vals = [_metric(r, "context_redundancy") for r in target_rows if _is_rollback(r)]
    success_vals = [x for x in success_vals if x is not None]
    rollback_vals = [x for x in rollback_vals if x is not None]
    if not success_vals:
        return 0.0
    bound = mean(success_vals) - 0.05
    if rollback_vals and mean(rollback_vals) > mean(success_vals):
        bound += 0.02
    return _clamp(bound)


def _new_intents_with_delta(
    prev_rule: Dict[str, Any] | None,
    candidate_intents: List[str],
    rows: List[Dict[str, Any]],
) -> List[str]:
    if prev_rule is None:
        return candidate_intents

    old_intents = set(prev_rule.get("conditions", {}).get("intent_type", []))
    if not old_intents:
        return candidate_intents

    success_count: Dict[str, int] = defaultdict(int)
    rollback_count: Dict[str, int] = defaultdict(int)
    for row in rows:
        intent = _extract_intent(row)
        if _is_rollback(row):
            rollback_count[intent] += 1
        else:
            success_count[intent] += 1

    candidate_set = set(candidate_intents)
    merged = set(old_intents & candidate_set)

    for intent in (candidate_set - old_intents):
        if success_count.get(intent, 0) > rollback_count.get(intent, 0):
            merged.add(intent)

    for intent in (old_intents - candidate_set):
        if rollback_count.get(intent, 0) <= success_count.get(intent, 0):
            merged.add(intent)

    if not merged:
        merged = candidate_set or old_intents
    return sorted(merged)


def merge_with_delta(
    prev_rule: Dict[str, Any] | None,
    new_rule: Dict[str, Any],
    rows: List[Dict[str, Any]],
    smoothing_factor: float,
) -> Dict[str, Any]:
    if prev_rule is None:
        return new_rule

    merged = deepcopy(new_rule)
    merged_conditions = merged.setdefault("conditions", {})
    merged_fallback = merged.setdefault("fallback", {})
    merged_threshold = merged_fallback.setdefault("rollback_threshold", {})

    prev_conditions = prev_rule.get("conditions", {})
    prev_threshold = prev_rule.get("fallback", {}).get("rollback_threshold", {})

    merged_conditions["context_density_min"] = smooth(
        prev_conditions.get("context_density_min"),
        _safe_float(merged_conditions.get("context_density_min"), 0.6),
        factor=smoothing_factor,
    )
    merged_conditions["difficulty_max"] = smooth(
        prev_conditions.get("difficulty_max"),
        _safe_float(merged_conditions.get("difficulty_max"), 0.85),
        factor=smoothing_factor,
    )
    merged_conditions["context_redundancy_min"] = smooth(
        prev_conditions.get("context_redundancy_min"),
        _safe_float(merged_conditions.get("context_redundancy_min"), 0.0),
        factor=smoothing_factor,
    )
    merged_threshold["coherence"] = smooth(
        prev_threshold.get("coherence"),
        _safe_float(merged_threshold.get("coherence"), 0.7),
        factor=smoothing_factor,
    )
    merged_threshold["sigma"] = smooth(
        prev_threshold.get("sigma"),
        _safe_float(merged_threshold.get("sigma"), 0.9),
        factor=smoothing_factor,
    )
    merged_conditions["intent_type"] = _new_intents_with_delta(
        prev_rule,
        list(merged_conditions.get("intent_type", [])),
        rows,
    )
    return merged


def update_law(
    input_jsonl: Path,
    base_rule: Path,
    output: Path,
    prev_rule_path: Path | None,
    smoothing_factor: float,
) -> Dict[str, Any]:
    rows = load_jsonl(input_jsonl)
    if not rows:
        raise ValueError(f"No valid records in {input_jsonl}")

    with base_rule.open("r", encoding="utf-8") as f:
        rule = json.load(f)

    candidate_rule = deepcopy(rule)
    conditions = candidate_rule.setdefault("conditions", {})
    fallback = candidate_rule.setdefault("fallback", {})
    rollback_threshold = fallback.setdefault("rollback_threshold", {})

    new_intents = estimate_intents(rows)
    new_density = estimate_density_min(rows)
    new_difficulty_max = estimate_difficulty_max(rows)
    new_redundancy_min = estimate_redundancy_min(rows)
    new_coherence = estimate_threshold(rows, "candidate_coherence", fallback=0.70)
    new_sigma = estimate_threshold(rows, "candidate_sigma", fallback=0.90)

    conditions["intent_type"] = new_intents
    conditions["context_density_min"] = new_density
    conditions["difficulty_max"] = new_difficulty_max
    conditions["context_redundancy_min"] = new_redundancy_min
    rollback_threshold["coherence"] = new_coherence
    rollback_threshold["sigma"] = new_sigma

    if prev_rule_path is None:
        prev_rule_path = output
    prev_rule = load_previous_rule(prev_rule_path)
    final_rule = merge_with_delta(
        prev_rule=prev_rule,
        new_rule=candidate_rule,
        rows=rows,
        smoothing_factor=smoothing_factor,
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as f:
        json.dump(final_rule, f, ensure_ascii=False, indent=2)
        f.write("\n")

    rollback_count = sum(1 for r in rows if _is_rollback(r))
    final_conditions = final_rule.get("conditions", {})
    final_threshold = final_rule.get("fallback", {}).get("rollback_threshold", {})
    return {
        "input_records": len(rows),
        "rollback_count": rollback_count,
        "rollback_rate": round(rollback_count / len(rows), 6),
        "intent_type": final_conditions.get("intent_type", new_intents),
        "context_density_min": round(
            _safe_float(final_conditions.get("context_density_min"), new_density),
            6,
        ),
        "difficulty_max": round(
            _safe_float(final_conditions.get("difficulty_max"), new_difficulty_max),
            6,
        ),
        "context_redundancy_min": round(
            _safe_float(final_conditions.get("context_redundancy_min"), new_redundancy_min),
            6,
        ),
        "coherence_threshold": round(_safe_float(final_threshold.get("coherence"), new_coherence), 6),
        "sigma_threshold": round(_safe_float(final_threshold.get("sigma"), new_sigma), 6),
        "delta_mode": prev_rule is not None,
        "prev_rule_path": str(prev_rule_path),
        "smoothing_factor": smoothing_factor,
        "output": str(output),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Update next law candidate from A/B output JSONL.")
    parser.add_argument("--input-jsonl", required=True, help="Path to ab_output.jsonl")
    parser.add_argument("--base-rule", default="no_stall/ab_test/law_candidate.json", help="Current law rule JSON")
    parser.add_argument("--output", default="no_stall/ab_test/law_candidate.next.json", help="Output next rule JSON")
    parser.add_argument(
        "--prev-rule",
        default=None,
        help="Previous generated rule JSON (default: use --output if exists).",
    )
    parser.add_argument(
        "--smoothing-factor",
        type=float,
        default=0.3,
        help="Delta learning smoothing factor in [0,1].",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    summary = update_law(
        input_jsonl=Path(args.input_jsonl),
        base_rule=Path(args.base_rule),
        output=Path(args.output),
        prev_rule_path=Path(args.prev_rule) if args.prev_rule else None,
        smoothing_factor=_clamp(_safe_float(args.smoothing_factor, 0.3)),
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
