"""Auto-accept promotion for law_candidate.next.json based on compare results."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict


def _load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _to_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _get_regression_cases(compare_payload: Dict[str, Any]) -> int:
    cmp = compare_payload.get("compare", {}) if isinstance(compare_payload.get("compare"), dict) else {}
    new_stats = compare_payload.get("new", {}) if isinstance(compare_payload.get("new"), dict) else {}
    value = cmp.get("regression_cases", new_stats.get("regression_cases", 0))
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def extract_rule_thresholds(rule_path: Path) -> Dict[str, float]:
    if not rule_path.exists():
        return {
            "coherence_th": 0.0,
            "sigma_th": 0.0,
            "density_min": 0.0,
            "difficulty_max": 0.0,
            "context_redundancy_min": 0.0,
        }
    try:
        payload = _load_json(rule_path)
    except (json.JSONDecodeError, OSError):
        return {
            "coherence_th": 0.0,
            "sigma_th": 0.0,
            "density_min": 0.0,
            "difficulty_max": 0.0,
            "context_redundancy_min": 0.0,
        }

    conditions = payload.get("conditions", {}) if isinstance(payload.get("conditions"), dict) else {}
    fallback = payload.get("fallback", {}) if isinstance(payload.get("fallback"), dict) else {}
    rollback = fallback.get("rollback_threshold", {}) if isinstance(fallback.get("rollback_threshold"), dict) else {}
    return {
        "coherence_th": _safe_float(rollback.get("coherence"), 0.0),
        "sigma_th": _safe_float(rollback.get("sigma"), 0.0),
        "density_min": _safe_float(conditions.get("context_density_min"), 0.0),
        "difficulty_max": _safe_float(conditions.get("difficulty_max"), 0.0),
        "context_redundancy_min": _safe_float(conditions.get("context_redundancy_min"), 0.0),
    }


def decide_accept(
    compare_payload: Dict[str, Any],
    require_rollback_improve: bool,
    require_cost_improve: bool,
    require_quality_ok: bool,
    min_score: float,
    max_regressions: int,
    require_causal_improve: bool,
    min_causal_effect: float,
) -> Dict[str, Any]:
    cmp = compare_payload.get("compare", {}) if isinstance(compare_payload.get("compare"), dict) else {}
    old_stats = compare_payload.get("old", {}) if isinstance(compare_payload.get("old"), dict) else {}
    new_stats = compare_payload.get("new", {}) if isinstance(compare_payload.get("new"), dict) else {}
    regression_cases = _get_regression_cases(compare_payload)

    rollback_improved = bool(cmp.get("rollback_improved", False))
    cost_improved = bool(cmp.get("cost_improved", False))
    quality_ok = bool(cmp.get("quality_ok", False))
    improvement_score = float(cmp.get("improvement_score", 0.0))
    causal_improved = bool(cmp.get("causal_improved", False))
    causal_effect = float(new_stats.get("avg_causal_effect_score", 0.0))

    rollback_ok = rollback_improved if require_rollback_improve else True
    cost_ok = cost_improved if require_cost_improve else True
    quality_gate_ok = quality_ok if require_quality_ok else True
    score_ok = improvement_score >= min_score
    regressions_ok = regression_cases <= max_regressions
    causal_ok = (causal_improved if require_causal_improve else True) and (causal_effect >= min_causal_effect)

    accepted = rollback_ok and cost_ok and quality_gate_ok and score_ok and regressions_ok and causal_ok
    reasons = []
    if not rollback_ok:
        reasons.append("rollback_not_improved")
    if not cost_ok:
        reasons.append("cost_not_improved")
    if not quality_gate_ok:
        reasons.append("quality_gate_failed")
    if not score_ok:
        reasons.append("score_below_threshold")
    if not regressions_ok:
        reasons.append("too_many_regressions")
    if not causal_ok:
        reasons.append("causal_effect_insufficient")
    return {
        "accepted": accepted,
        "reasons": reasons,
        "checks": {
            "rollback_ok": rollback_ok,
            "cost_ok": cost_ok,
            "quality_ok": quality_gate_ok,
            "score_ok": score_ok,
            "regressions_ok": regressions_ok,
            "causal_ok": causal_ok,
        },
        "metrics": {
            "rollback_improved": rollback_improved,
            "cost_improved": cost_improved,
            "quality_ok": quality_ok,
            "improvement_score": improvement_score,
            "regression_cases": regression_cases,
            "causal_improved": causal_improved,
            "causal_effect_score": causal_effect,
        },
        "old_stats": {
            "rollback_rate": float(old_stats.get("rollback_rate", 0.0)),
            "avg_cost_reduction_ratio": float(old_stats.get("avg_cost_reduction_ratio", 0.0)),
            "avg_quality_diff": float(old_stats.get("avg_quality_diff", 0.0)),
        },
        "new_stats": {
            "rollback_rate": float(new_stats.get("rollback_rate", 0.0)),
            "avg_cost_reduction_ratio": float(new_stats.get("avg_cost_reduction_ratio", 0.0)),
            "avg_quality_diff": float(new_stats.get("avg_quality_diff", 0.0)),
            "avg_causal_effect_score": float(new_stats.get("avg_causal_effect_score", 0.0)),
        },
    }


def promote_rule(
    next_rule: Path,
    active_rule: Path,
    create_backup: bool = True,
) -> Dict[str, str]:
    if not next_rule.exists():
        raise FileNotFoundError(f"next rule not found: {next_rule}")

    backup_path = ""
    if create_backup and active_rule.exists():
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = active_rule.with_suffix(active_rule.suffix + f".bak.{ts}")
        shutil.copy2(active_rule, backup)
        backup_path = str(backup)

    active_rule.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(next_rule, active_rule)
    return {"active_rule": str(active_rule), "backup": backup_path}


def append_report(
    report_path: Path,
    decision: Dict[str, Any],
    args: argparse.Namespace,
    promoted: Dict[str, str],
    threshold_before: Dict[str, float],
    threshold_after: Dict[str, float],
) -> None:
    report_path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp": datetime.now().isoformat(),
        "accepted": bool(decision.get("accepted", False)),
        "reasons": decision.get("reasons", []),
        "rollback_old": decision.get("old_stats", {}).get("rollback_rate", 0.0),
        "rollback_new": decision.get("new_stats", {}).get("rollback_rate", 0.0),
        "cost_old": decision.get("old_stats", {}).get("avg_cost_reduction_ratio", 0.0),
        "cost_new": decision.get("new_stats", {}).get("avg_cost_reduction_ratio", 0.0),
        "quality_old": decision.get("old_stats", {}).get("avg_quality_diff", 0.0),
        "quality_new": decision.get("new_stats", {}).get("avg_quality_diff", 0.0),
        "quality_ok": decision.get("metrics", {}).get("quality_ok", False),
        "score": decision.get("metrics", {}).get("improvement_score", 0.0),
        "causal_effect_score": decision.get("metrics", {}).get("causal_effect_score", 0.0),
        "causal_improved": decision.get("metrics", {}).get("causal_improved", False),
        "regression_cases": decision.get("metrics", {}).get("regression_cases", 0),
        "coherence_th_before": threshold_before.get("coherence_th", 0.0),
        "coherence_th_after": threshold_after.get("coherence_th", 0.0),
        "sigma_th_before": threshold_before.get("sigma_th", 0.0),
        "sigma_th_after": threshold_after.get("sigma_th", 0.0),
        "density_min_before": threshold_before.get("density_min", 0.0),
        "density_min_after": threshold_after.get("density_min", 0.0),
        "difficulty_max_before": threshold_before.get("difficulty_max", 0.0),
        "difficulty_max_after": threshold_after.get("difficulty_max", 0.0),
        "context_redundancy_min_before": threshold_before.get("context_redundancy_min", 0.0),
        "context_redundancy_min_after": threshold_after.get("context_redundancy_min", 0.0),
        "rules": {
            "next_rule": str(args.next_rule),
            "active_rule": str(args.active_rule),
            "backup": promoted.get("backup", ""),
        },
        "policy": {
            "require_rollback_improve": _to_bool(args.require_rollback_improve),
            "require_cost_improve": _to_bool(args.require_cost_improve),
            "require_quality_ok": _to_bool(args.require_quality_ok),
            "min_score": float(args.min_score),
            "max_regressions": int(args.max_regressions),
            "require_causal_improve": _to_bool(args.require_causal_improve),
            "min_causal_effect": float(args.min_causal_effect),
        },
    }
    with report_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Auto-accept next law rule based on compare_result.json")
    parser.add_argument("--compare", required=True, help="Path to compare_result.json")
    parser.add_argument("--next-rule", default="no_stall/ab_test/law_candidate.next.json", help="Next rule JSON")
    parser.add_argument("--active-rule", default="no_stall/ab_test/law_candidate.json", help="Active rule JSON")
    parser.add_argument("--min-score", type=float, default=0.0, help="Minimum improvement score")
    parser.add_argument("--max-regressions", type=int, default=3, help="Maximum allowed regression cases")
    parser.add_argument("--require-rollback-improve", default="true", help="Require rollback improvement")
    parser.add_argument("--require-cost-improve", default="true", help="Require cost improvement")
    parser.add_argument("--require-quality-ok", default="true", help="Require quality gate")
    parser.add_argument("--backup-active", default="true", help="Backup active rule before promotion")
    parser.add_argument("--require-causal-improve", default="false", help="Require causal effect improvement")
    parser.add_argument("--min-causal-effect", type=float, default=0.0, help="Minimum avg causal effect score")
    parser.add_argument(
        "--emit-report",
        default="",
        help="Optional JSONL path to append daily auto-accept decisions.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    compare_payload = _load_json(Path(args.compare))
    active_rule_path = Path(args.active_rule)
    next_rule_path = Path(args.next_rule)
    threshold_before = extract_rule_thresholds(active_rule_path)
    threshold_after = extract_rule_thresholds(next_rule_path)

    decision = decide_accept(
        compare_payload=compare_payload,
        require_rollback_improve=_to_bool(args.require_rollback_improve),
        require_cost_improve=_to_bool(args.require_cost_improve),
        require_quality_ok=_to_bool(args.require_quality_ok),
        min_score=float(args.min_score),
        max_regressions=int(args.max_regressions),
        require_causal_improve=_to_bool(args.require_causal_improve),
        min_causal_effect=float(args.min_causal_effect),
    )

    promoted = {}
    if decision["accepted"]:
        promoted = promote_rule(
            next_rule=next_rule_path,
            active_rule=active_rule_path,
            create_backup=_to_bool(args.backup_active),
        )
    if args.emit_report:
        append_report(
            report_path=Path(args.emit_report),
            decision=decision,
            args=args,
            promoted=promoted,
            threshold_before=threshold_before,
            threshold_after=threshold_after,
        )

    print("=== Auto-Accept Decision ===")
    print(f"rollback improved: {decision['metrics']['rollback_improved']}")
    print(f"cost improved:     {decision['metrics']['cost_improved']}")
    print(f"quality ok:        {decision['metrics']['quality_ok']}")
    print(f"improvement score: {decision['metrics']['improvement_score']:.6f}")
    print(f"regression cases:  {decision['metrics']['regression_cases']}")
    print(f"causal improved:   {decision['metrics']['causal_improved']}")
    print(f"causal effect:     {decision['metrics']['causal_effect_score']:.6f}")
    print(f"ACCEPT?:           {decision['accepted']}")
    if decision.get("reasons"):
        print(f"reasons:           {', '.join(decision['reasons'])}")
    if decision["accepted"]:
        print(f"-> ACCEPTED: {promoted['active_rule']}")
        if promoted.get("backup"):
            print(f"-> BACKUP:   {promoted['backup']}")
    else:
        print("-> REJECTED: keeping previous active rule")
    if args.emit_report:
        print(f"-> REPORT:   {args.emit_report}")


if __name__ == "__main__":
    main()
