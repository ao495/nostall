"""Calculate law maturity score and update lifecycle state."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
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


def _norm(value: float, max_value: float) -> float:
    if max_value <= 0:
        return 0.0
    return max(0.0, min(1.0, value / max_value))


def _parse_iso(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extract_last_used(accept_rows: List[Dict[str, Any]], fallback: str = "") -> str:
    accepted_ts: List[datetime] = []
    for row in accept_rows:
        if not bool(row.get("accepted", False)):
            continue
        ts = _parse_iso(row.get("timestamp"))
        if ts is not None:
            accepted_ts.append(ts)
    if accepted_ts:
        return max(accepted_ts).isoformat()
    return fallback


def _days_since(timestamp_iso: str) -> float:
    ts = _parse_iso(timestamp_iso)
    if ts is None:
        return 0.0
    return max(0.0, (datetime.now(timezone.utc) - ts).total_seconds() / 86400.0)


def _mean(values: List[float], default: float = 0.0) -> float:
    if not values:
        return default
    return sum(values) / len(values)


def _std(values: List[float]) -> float:
    if not values:
        return 0.0
    m = _mean(values, 0.0)
    variance = _mean([(x - m) ** 2 for x in values], 0.0)
    return variance ** 0.5


def _percentile(values: List[float], q: float, default: float = 0.0) -> float:
    if not values:
        return default
    v = sorted(values)
    idx = int(round((len(v) - 1) * max(0.0, min(1.0, q))))
    return v[idx]


def _compute_metrics(
    auto_accept_rows: List[Dict[str, Any]],
    causal_rows: List[Dict[str, Any]],
    max_adoption_count: float,
    max_decay_days: float,
) -> Dict[str, float | str | int]:
    accepted_rows = [r for r in auto_accept_rows if bool(r.get("accepted", False))]
    adoption_count = len(accepted_rows)
    adoption_norm = _norm(float(adoption_count), max_adoption_count)

    effect_values = [_safe_float(r.get("score"), 0.0) for r in accepted_rows]
    avg_effect = max(0.0, _mean(effect_values, 0.0))

    reg_cases = [max(0.0, _safe_float(r.get("regression_cases"), 0.0)) for r in auto_accept_rows]
    reg_rate = 0.0
    if reg_cases:
        reg_rate = _mean([1.0 if x > 0.0 else 0.0 for x in reg_cases], 0.0)

    causal_strength_values = [_safe_float(r.get("causal_effect_score"), 0.0) for r in causal_rows]
    if not causal_strength_values:
        causal_strength_values = [_safe_float(r.get("causal_effect_score"), 0.0) for r in auto_accept_rows]
    causal_strength = max(0.0, min(1.0, _mean(causal_strength_values, 0.0)))

    last_used = _extract_last_used(auto_accept_rows, "")
    decay_days = _days_since(last_used)
    decay_factor = _norm(decay_days, max_decay_days)
    if not last_used:
        last_used = ""

    return {
        "adoption_count": adoption_count,
        "adoption_count_norm": round(adoption_norm, 6),
        "effect_mean": round(avg_effect, 6),
        "regression_rate": round(reg_rate, 6),
        "causal_strength": round(causal_strength, 6),
        "last_used": last_used,
        "decay_factor": round(decay_factor, 6),
        "decay_days": round(decay_days, 6),
    }


def _maturity_score(
    metrics: Dict[str, float | str | int],
    w1: float,
    w2: float,
    w3: float,
    w4: float,
    w5: float,
) -> float:
    score = (
        w1 * _safe_float(metrics.get("adoption_count_norm"), 0.0)
        + w2 * _safe_float(metrics.get("effect_mean"), 0.0)
        - w3 * _safe_float(metrics.get("regression_rate"), 0.0)
        + w4 * _safe_float(metrics.get("causal_strength"), 0.0)
        - w5 * _safe_float(metrics.get("decay_factor"), 0.0)
    )
    return max(0.0, min(1.0, score))


def _decide_state(
    adoption_count: int,
    regression_rate: float,
    maturity_score: float,
    decay_factor: float,
    has_observation: bool,
) -> str:
    if not has_observation:
        return "candidate"
    if regression_rate >= 0.4 or maturity_score < 0.3 or decay_factor >= 0.85:
        return "deprecated"
    if maturity_score >= 0.75 and regression_rate < 0.15:
        return "stable"
    if adoption_count >= 3 and regression_rate < 0.3:
        return "active"
    return "candidate"


def _update_rule_lifecycle(rule: Dict[str, Any], lifecycle: Dict[str, Any]) -> None:
    rule["lifecycle"] = lifecycle


def _summarize_state_counts(rule_payloads: List[Tuple[Path, Dict[str, Any]]]) -> Dict[str, int]:
    counts = {"candidate": 0, "active": 0, "stable": 0, "deprecated": 0}
    for _, payload in rule_payloads:
        lifecycle = payload.get("lifecycle", {}) if isinstance(payload.get("lifecycle"), dict) else {}
        state = str(lifecycle.get("state", "candidate"))
        counts[state] = counts.get(state, 0) + 1
    return counts


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Compute law lifecycle maturity and update state.")
    parser.add_argument(
        "--rule-files",
        nargs="+",
        default=[
            "no_stall/ab_test/law_candidate.json",
            "no_stall/ab_test/law_candidate.next.json",
            "no_stall/ab_test/law.json",
        ],
        help="Rule JSON files to update lifecycle fields.",
    )
    parser.add_argument(
        "--auto-accept-report",
        default="no_stall/ab_test/auto_accept_report.jsonl",
        help="Auto-accept JSONL report",
    )
    parser.add_argument(
        "--causal-adoption-report",
        default="no_stall/research/causal_adoption_report.jsonl",
        help="Causal adoption JSONL report",
    )
    parser.add_argument(
        "--output-json",
        default="no_stall/research/law_lifecycle_data.json",
        help="Output aggregate lifecycle JSON",
    )
    parser.add_argument(
        "--emit-report",
        default="no_stall/research/law_lifecycle_report.jsonl",
        help="Append lifecycle snapshot JSONL",
    )
    parser.add_argument("--max-adoption-count", type=float, default=12.0)
    parser.add_argument("--max-decay-days", type=float, default=30.0)
    parser.add_argument("--w1", type=float, default=0.30, help="weight: adoption_count_norm")
    parser.add_argument("--w2", type=float, default=0.25, help="weight: avg_effect_improvement")
    parser.add_argument("--w3", type=float, default=0.25, help="weight: regression_rate")
    parser.add_argument("--w4", type=float, default=0.25, help="weight: causal_strength")
    parser.add_argument("--w5", type=float, default=0.15, help="weight: decay_factor")
    parser.add_argument(
        "--dump-stats",
        action="store_true",
        help="Print lifecycle-related score/regression distribution and exit without writes.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    auto_accept_rows = _read_jsonl(Path(args.auto_accept_report))
    causal_rows = _read_jsonl(Path(args.causal_adoption_report))

    if args.dump_stats:
        accepted_rows = [r for r in auto_accept_rows if bool(r.get("accepted", False))]
        score_values = [_safe_float(r.get("score"), 0.0) for r in accepted_rows]
        regression_values = [_safe_float(r.get("regression_cases"), 0.0) for r in auto_accept_rows]
        regression_rate_values = [1.0 if x > 0.0 else 0.0 for x in regression_values]
        median_maturity = _percentile(score_values, 0.50, 0.0)
        p25_maturity = _percentile(score_values, 0.25, 0.0)
        p75_maturity = _percentile(score_values, 0.75, 0.0)
        iqr_maturity = max(0.0, p75_maturity - p25_maturity)
        recommended_min_maturity = max(0.0, min(1.0, median_maturity - 0.5 * iqr_maturity))

        median_reg = _percentile(regression_values, 0.50, 0.0)
        p25_reg = _percentile(regression_values, 0.25, 0.0)
        p75_reg = _percentile(regression_values, 0.75, 0.0)
        iqr_reg = max(0.0, p75_reg - p25_reg)
        recommended_max_regression = max(0.0, median_reg + 0.8 * iqr_reg)

        payload = {
            "count_auto_accept": len(auto_accept_rows),
            "count_accepted": len(accepted_rows),
            "score": {
                "mean": round(_mean(score_values, 0.0), 6),
                "p25": round(p25_maturity, 6),
                "p50": round(median_maturity, 6),
                "p75": round(p75_maturity, 6),
            },
            "regression_cases": {
                "mean": round(_mean(regression_values, 0.0), 6),
                "std": round(_std(regression_values), 6),
                "p25": round(p25_reg, 6),
                "p50": round(median_reg, 6),
                "p75": round(p75_reg, 6),
                "rate_mean": round(_mean(regression_rate_values, 0.0), 6),
            },
            "robust": {
                "median_maturity": round(median_maturity, 6),
                "iqr_maturity": round(iqr_maturity, 6),
                "recommended_min_maturity": round(recommended_min_maturity, 6),
                "median_regression": round(median_reg, 6),
                "iqr_regression": round(iqr_reg, 6),
                "recommended_max_regression": round(recommended_max_regression, 6),
            },
            "recommendation": {
                "min_maturity_candidate": round(recommended_min_maturity, 6),
                "max_regression_candidate": round(
                    recommended_max_regression,
                    6,
                ),
            },
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    metrics = _compute_metrics(
        auto_accept_rows=auto_accept_rows,
        causal_rows=causal_rows,
        max_adoption_count=float(args.max_adoption_count),
        max_decay_days=float(args.max_decay_days),
    )
    maturity_score = _maturity_score(
        metrics=metrics,
        w1=float(args.w1),
        w2=float(args.w2),
        w3=float(args.w3),
        w4=float(args.w4),
        w5=float(args.w5),
    )
    state = _decide_state(
        adoption_count=int(metrics.get("adoption_count", 0)),
        regression_rate=_safe_float(metrics.get("regression_rate"), 0.0),
        maturity_score=maturity_score,
        decay_factor=_safe_float(metrics.get("decay_factor"), 0.0),
        has_observation=bool(auto_accept_rows) or bool(causal_rows),
    )

    lifecycle = {
        "state": state,
        "adoption_count": int(metrics.get("adoption_count", 0)),
        "effect_mean": _safe_float(metrics.get("effect_mean"), 0.0),
        "regression_rate": _safe_float(metrics.get("regression_rate"), 0.0),
        "causal_strength": _safe_float(metrics.get("causal_strength"), 0.0),
        "last_used": str(metrics.get("last_used", "")),
        "decay_factor": _safe_float(metrics.get("decay_factor"), 0.0),
        "maturity_score": round(maturity_score, 6),
        "updated_utc": _iso_now(),
    }

    updated_rules: List[Tuple[Path, Dict[str, Any]]] = []
    for rule_file in args.rule_files:
        path = Path(rule_file)
        if not path.exists():
            continue
        payload = _read_json(path)
        if not isinstance(payload, dict):
            continue
        _update_rule_lifecycle(payload, lifecycle)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        updated_rules.append((path, payload))

    state_counts = _summarize_state_counts(updated_rules)
    output_payload = {
        "generated_utc": _iso_now(),
        "maturity": lifecycle,
        "state_counts": state_counts,
        "rule_files": [str(p) for p, _ in updated_rules],
    }

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(output_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    report_path = Path(args.emit_report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(output_payload, ensure_ascii=False) + "\n")

    print(f"maturity_state={state}")
    print(f"maturity_score={lifecycle['maturity_score']:.6f}")
    print(f"updated_rules={len(updated_rules)}")
    print(f"output_json={out_json}")
    print(f"report_jsonl={report_path}")


if __name__ == "__main__":
    main()
