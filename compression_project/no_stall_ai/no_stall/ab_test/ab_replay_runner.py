"""A/B replay runner for API reduction experiments."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List

from no_stall.ab_test.ab_metrics import (
    GateThreshold,
    aggregate_metrics,
    coherence_from_record,
    estimate_tokens,
    gate_check,
    normalize_quality,
    quality_from_record,
    sigma_from_record,
)
from no_stall.ab_test.candidate_rule_loader import evaluate_rule, load_rule
from no_stall.ab_test.difficulty_estimator import estimate_semantic_difficulty
from no_stall.ab_test.redundancy_estimator import estimate_context_redundancy


SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_RULE_FILE = SCRIPT_DIR / "law_candidate.json"
DEFAULT_OUTPUT_FILE = SCRIPT_DIR / "ab_output.jsonl"


def _read_jsonl(path: Path, limit: int | None = None) -> Iterable[Dict[str, Any]]:
    count = 0
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if limit is not None and count >= limit:
                break
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            count += 1
            yield row


def _pick(record: Dict[str, Any], keys: List[str], default: Any = None) -> Any:
    for key in keys:
        if key in record and record[key] is not None:
            return record[key]
    return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _baseline_fields(record: Dict[str, Any]) -> Dict[str, Any]:
    input_text = _pick(record, ["input", "task_summary", "prompt", "query"], "")
    baseline_output = _pick(
        record,
        ["baseline_output", "baseline_response", "output", "final_response", "response"],
        "",
    )
    baseline_cost = _as_float(
        _pick(record, ["baseline_cost", "cost", "baseline_tokens", "token_cost"], None),
        0.0,
    )
    if baseline_cost <= 0:
        baseline_cost = float(estimate_tokens(baseline_output))

    baseline_quality = quality_from_record(record, prefix="baseline_")
    if baseline_quality <= 0:
        baseline_quality = normalize_quality(_pick(record, ["quality_score", "confidence"], 0.0))
    baseline_coherence = coherence_from_record(record, str(baseline_output), prefix="baseline_")
    baseline_sigma = sigma_from_record(record, prefix="baseline_")
    if baseline_sigma <= 0:
        baseline_sigma = baseline_quality

    return {
        "input_text": input_text,
        "baseline_output": baseline_output,
        "baseline_cost": baseline_cost,
        "baseline_quality": baseline_quality,
        "baseline_coherence": baseline_coherence,
        "baseline_sigma": baseline_sigma,
    }


def _simulate_candidate(
    record: Dict[str, Any],
    baseline: Dict[str, Any],
    rule: Dict[str, Any],
    only_new_sources: str | None = None,
) -> Dict[str, Any]:
    candidate_output = _pick(
        record,
        ["candidate_output", "candidate_response", "output_candidate"],
        baseline["baseline_output"],
    )
    candidate_cost = _as_float(
        _pick(record, ["candidate_cost", "candidate_tokens"], None),
        0.0,
    )
    candidate_quality = quality_from_record(record, prefix="candidate_")
    candidate_coherence = coherence_from_record(record, str(candidate_output), prefix="candidate_")
    candidate_sigma = sigma_from_record(record, prefix="candidate_")

    difficulty_pack = estimate_semantic_difficulty(str(baseline["input_text"]))
    redundancy_pack = estimate_context_redundancy(str(baseline["input_text"]))
    semantic_difficulty = _as_float(difficulty_pack.get("semantic_difficulty"), 0.0)
    context_redundancy = _as_float(redundancy_pack.get("context_redundancy"), 0.0)

    use_internal, checks = evaluate_rule(
        rule,
        {
            **record,
            **baseline,
            "semantic_difficulty": semantic_difficulty,
            "context_redundancy": context_redundancy,
        },
    )
    params = rule.get("params", {})
    internal_cost_multiplier = _as_float(params.get("internal_cost_multiplier", 0.35), 0.35)
    internal_quality_penalty = _as_float(params.get("internal_quality_penalty", 0.01), 0.01)

    causal_effect_score = 0.0
    applied_causal_rule_ids: List[str] = []
    allowed_sources = None
    if only_new_sources:
        raw = str(only_new_sources).replace(",", " ")
        allowed_sources = {x.strip().lower() for x in raw.split() if x.strip()}
    for cr in rule.get("causal_rules", []):
        if not isinstance(cr, dict) or not bool(cr.get("active", False)):
            continue
        if allowed_sources is not None:
            src = str(cr.get("source", "")).strip().lower()
            if src not in allowed_sources:
                continue
        if_text = str(cr.get("if", "")).lower()
        then_text = str(cr.get("then", "")).lower()
        conf = _as_float(cr.get("confidence", 0.0), 0.0)
        matched = False
        if "redundancy" in if_text and context_redundancy > 0.18:
            matched = True
        if "difficulty" in if_text and semantic_difficulty > 0.45:
            matched = True
        if "variability" in if_text and semantic_difficulty > 0.4:
            matched = True
        if matched:
            applied_causal_rule_ids.append(str(cr.get("id", "unknown")))
            if "decrease" in then_text and "rollback" in then_text:
                causal_effect_score += 0.03 * conf
            elif "prefer_internal" in then_text or "internal" in then_text:
                causal_effect_score += 0.02 * conf
            elif "increase" in then_text and "difficulty" in then_text:
                causal_effect_score -= 0.01 * conf

    causal_effect_score = max(-0.2, min(0.2, causal_effect_score))

    if candidate_cost <= 0:
        if use_internal:
            candidate_cost = max(1.0, baseline["baseline_cost"] * max(0.2, internal_cost_multiplier - causal_effect_score))
        else:
            candidate_cost = baseline["baseline_cost"]
    if candidate_quality <= 0:
        if use_internal:
            candidate_quality = max(0.0, baseline["baseline_quality"] - max(0.0, internal_quality_penalty - causal_effect_score / 2.0))
        else:
            candidate_quality = baseline["baseline_quality"]
    if candidate_coherence <= 0:
        candidate_coherence = candidate_quality
    if candidate_sigma <= 0:
        candidate_sigma = candidate_quality

    return {
        "candidate_output": candidate_output,
        "candidate_cost": candidate_cost,
        "candidate_quality": candidate_quality,
        "candidate_coherence": candidate_coherence,
        "candidate_sigma": candidate_sigma,
        "use_internal": use_internal,
        "rule_checks": checks,
        "semantic_difficulty": semantic_difficulty,
        "context_redundancy": context_redundancy,
        "difficulty_features": difficulty_pack.get("features", {}),
        "redundancy_features": redundancy_pack.get("features", {}),
        "applied_causal_rule_ids": applied_causal_rule_ids,
        "causal_effect_score": causal_effect_score,
    }


def replay_once(record: Dict[str, Any], rule: Dict[str, Any], only_new_sources: str | None = None) -> Dict[str, Any]:
    baseline = _baseline_fields(record)
    candidate = _simulate_candidate(record, baseline, rule, only_new_sources=only_new_sources)

    rb = rule.get("fallback", {}).get("rollback_threshold", {})
    threshold = GateThreshold(
        coherence=_as_float(rb.get("coherence", 0.65), 0.65),
        sigma=_as_float(rb.get("sigma", 0.90), 0.90),
    )
    quality_gate = gate_check(candidate["candidate_coherence"], candidate["candidate_sigma"], threshold)

    final_cost = baseline["baseline_cost"] if quality_gate["rollback"] else candidate["candidate_cost"]
    final_quality = baseline["baseline_quality"] if quality_gate["rollback"] else candidate["candidate_quality"]

    task_id = _pick(record, ["task_id", "id"], "")
    if not task_id:
        task_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f")

    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "task_id": task_id,
        "input": baseline["input_text"],
        "baseline_output": baseline["baseline_output"],
        "candidate_output": candidate["candidate_output"],
        "routing": {
            "rule_id": rule.get("rule_id", "unknown"),
            "candidate_route": "internal" if candidate["use_internal"] else "external",
            "final_route": "baseline_rollback" if quality_gate["rollback"] else (
                "internal" if candidate["use_internal"] else "external"
            ),
            "rule_checks": candidate["rule_checks"],
            "causal_rule_ids": candidate["applied_causal_rule_ids"],
            "causal_source_filter": only_new_sources or "",
        },
        "metrics": {
            "baseline_cost": round(baseline["baseline_cost"], 6),
            "candidate_cost": round(candidate["candidate_cost"], 6),
            "final_cost": round(final_cost, 6),
            "baseline_quality": round(baseline["baseline_quality"], 6),
            "candidate_quality": round(candidate["candidate_quality"], 6),
            "final_quality": round(final_quality, 6),
            "quality_delta": round(candidate["candidate_quality"] - baseline["baseline_quality"], 6),
            "cost_reduction_ratio": round(
                0.0
                if baseline["baseline_cost"] <= 0
                else (baseline["baseline_cost"] - final_cost) / baseline["baseline_cost"],
                6,
            ),
            "baseline_coherence": round(baseline["baseline_coherence"], 6),
            "candidate_coherence": round(candidate["candidate_coherence"], 6),
            "baseline_sigma": round(baseline["baseline_sigma"], 6),
            "candidate_sigma": round(candidate["candidate_sigma"], 6),
            "semantic_difficulty": round(candidate["semantic_difficulty"], 6),
            "context_redundancy": round(candidate["context_redundancy"], 6),
            "causal_effect_score": round(candidate["causal_effect_score"], 6),
            "delta_rollback_caused": round(max(0.0, candidate["causal_effect_score"]), 6),
            "delta_cost_caused": round(max(0.0, candidate["causal_effect_score"]), 6),
            "delta_quality_caused": round(max(0.0, candidate["causal_effect_score"] / 2.0), 6),
        },
        "signals": {
            "difficulty_features": candidate["difficulty_features"],
            "redundancy_features": candidate["redundancy_features"],
        },
        "quality_gate": quality_gate,
    }
    return result


def run_replay(
    input_file: Path,
    output_file: Path,
    rule_file: Path,
    limit: int | None,
    only_new_sources: str | None = None,
) -> Dict[str, Any]:
    rule = load_rule(rule_file)
    results: List[Dict[str, Any]] = []

    output_file.parent.mkdir(parents=True, exist_ok=True)
    with output_file.open("w", encoding="utf-8") as out:
        for record in _read_jsonl(input_file, limit=limit):
            row = replay_once(record, rule, only_new_sources=only_new_sources)
            results.append(row)
            out.write(json.dumps(row, ensure_ascii=False) + "\n")

    summary = {
        "input_file": str(input_file),
        "output_file": str(output_file),
        "rule_file": str(rule_file),
        "summary": aggregate_metrics(results),
    }
    return summary


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="A/B replay runner for NoStall API reduction experiments.")
    parser.add_argument("--input-file", required=True, help="Input JSONL file.")
    parser.add_argument("--output-file", default=str(DEFAULT_OUTPUT_FILE), help="Output JSONL path.")
    parser.add_argument("--rule-file", default=str(DEFAULT_RULE_FILE), help="Rule JSON path.")
    parser.add_argument("--limit", type=int, default=None, help="Optional max number of rows.")
    parser.add_argument(
        "--only-new-sources",
        default="",
        help="Optional source filter for active causal_rules (e.g. 'hyper' or 'hyper,insight').",
    )
    return parser


def main() -> None:
    parser = _build_arg_parser()
    args = parser.parse_args()

    summary = run_replay(
        input_file=Path(args.input_file),
        output_file=Path(args.output_file),
        rule_file=Path(args.rule_file),
        limit=args.limit,
        only_new_sources=(args.only_new_sources.strip() or None),
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
