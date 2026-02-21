"""Auto-retire deprecated law rules and archive them."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _retire_whole_rule(
    payload: Dict[str, Any],
    min_maturity: float,
    max_regression: float,
) -> bool:
    lifecycle = payload.get("lifecycle", {}) if isinstance(payload.get("lifecycle"), dict) else {}
    maturity_score = _safe_float(lifecycle.get("maturity_score"), 0.0)
    regression_rate = _safe_float(lifecycle.get("regression_rate"), 0.0)
    state = str(lifecycle.get("state", "candidate"))

    should_retire = state == "deprecated"
    if state in {"active", "stable"}:
        should_retire = should_retire or regression_rate >= max_regression or maturity_score < min_maturity
    if should_retire:
        lifecycle["state"] = "deprecated"
        lifecycle["updated_utc"] = _iso_now()
        payload["lifecycle"] = lifecycle
    return should_retire


def _retire_reason(
    payload: Dict[str, Any],
    min_maturity: float,
    max_regression: float,
) -> Dict[str, Any]:
    lifecycle = payload.get("lifecycle", {}) if isinstance(payload.get("lifecycle"), dict) else {}
    state = str(lifecycle.get("state", "candidate"))
    maturity_score = _safe_float(lifecycle.get("maturity_score"), 0.0)
    regression_rate = _safe_float(lifecycle.get("regression_rate"), 0.0)
    adoption_count = int(_safe_float(lifecycle.get("adoption_count"), 0.0))
    effect_mean = _safe_float(lifecycle.get("effect_mean"), 0.0)
    effect_decay = _safe_float(lifecycle.get("effect_decay"), 0.0)

    why_maturity = state in {"active", "stable"} and maturity_score < min_maturity
    why_regression = state in {"active", "stable"} and regression_rate >= max_regression
    why_state = state == "deprecated"

    if why_state or (why_maturity and why_regression):
        action = "retire"
    elif why_maturity or why_regression:
        action = "borderline"
    else:
        action = "keep"

    return {
        "why_state_deprecated": why_state,
        "why_maturity": why_maturity,
        "why_regression": why_regression,
        "recommended_action": action,
        "evidence": {
            "state": state,
            "maturity_score": maturity_score,
            "regression_rate": regression_rate,
            "adoption_count": adoption_count,
            "effect_mean": effect_mean,
            "effect_decay": effect_decay,
            "threshold_min_maturity": min_maturity,
            "threshold_max_regression": max_regression,
        },
    }


def _retire_causal_rules(
    payload: Dict[str, Any],
    min_confidence: float,
) -> List[Dict[str, Any]]:
    retired: List[Dict[str, Any]] = []
    rules = payload.get("causal_rules", [])
    if not isinstance(rules, list):
        return retired

    keep: List[Dict[str, Any]] = []
    for row in rules:
        if not isinstance(row, dict):
            continue
        active = bool(row.get("active", False))
        confidence = _safe_float(row.get("confidence"), 0.0)
        if (not active) and confidence < min_confidence:
            row["retired_utc"] = _iso_now()
            retired.append(row)
        else:
            keep.append(row)

    payload["causal_rules"] = keep
    return retired


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Auto retire deprecated laws.")
    parser.add_argument(
        "--law-file",
        default="",
        help="Single rule JSON file (shortcut). Can be combined with --rule-files.",
    )
    parser.add_argument(
        "--rule-files",
        nargs="+",
        default=[
            "no_stall/ab_test/law_candidate.json",
            "no_stall/ab_test/law_candidate.next.json",
            "no_stall/ab_test/law.json",
        ],
        help="Rule JSON files to evaluate",
    )
    parser.add_argument("--archive-dir", default="no_stall/ab_test/law_archived")
    parser.add_argument("--emit-report", default="no_stall/research/law_retire_report.jsonl")
    parser.add_argument("--min-maturity", type=float, default=0.30)
    parser.add_argument("--max-regression", type=float, default=0.40)
    parser.add_argument("--min-causal-confidence", type=float, default=0.55)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Evaluate retirement candidates without writing files.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    archive_dir = Path(args.archive_dir)
    archive_dir.mkdir(parents=True, exist_ok=True)
    report_path = Path(args.emit_report)

    target_rule_files: List[str] = []
    if args.law_file:
        target_rule_files.append(str(args.law_file))
    target_rule_files.extend(list(args.rule_files or []))
    # unique while preserving order
    seen = set()
    ordered_rule_files: List[str] = []
    for rf in target_rule_files:
        if rf in seen:
            continue
        seen.add(rf)
        ordered_rule_files.append(rf)

    retired_files = 0
    retired_causal_total = 0
    dry_run_candidates: List[Dict[str, Any]] = []
    for rule_file in ordered_rule_files:
        path = Path(rule_file)
        if not path.exists():
            continue
        payload = _read_json(path)
        if not isinstance(payload, dict):
            continue

        before_state = str(
            payload.get("lifecycle", {}).get("state", "candidate")
            if isinstance(payload.get("lifecycle"), dict)
            else "candidate"
        )

        reason = _retire_reason(
            payload=payload,
            min_maturity=float(args.min_maturity),
            max_regression=float(args.max_regression),
        )
        retire_file = _retire_whole_rule(
            payload=payload,
            min_maturity=float(args.min_maturity),
            max_regression=float(args.max_regression),
        )
        retired_causal = _retire_causal_rules(
            payload=payload,
            min_confidence=float(args.min_causal_confidence),
        )
        retired_causal_total += len(retired_causal)

        if retire_file or retired_causal:
            if not args.dry_run:
                _write_json(path, payload)

        archive_path = ""
        if retire_file and (not args.dry_run):
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            archive_path = archive_dir / f"{path.stem}.{ts}.json"
            _write_json(
                archive_path,
                {
                    "archived_utc": _iso_now(),
                    "source_file": str(path),
                    "payload": payload,
                },
            )
            retired_files += 1
        elif retire_file and args.dry_run:
            retired_files += 1

        event = {
            "timestamp": _iso_now(),
            "event": "law_retire",
            "law_file": str(path),
            "from_state": before_state,
            "to_state": payload.get("lifecycle", {}).get("state", "candidate")
            if isinstance(payload.get("lifecycle"), dict)
            else "candidate",
            "maturity_score": _safe_float(
                payload.get("lifecycle", {}).get("maturity_score", 0.0)
                if isinstance(payload.get("lifecycle"), dict)
                else 0.0,
                0.0,
            ),
            "regression_rate": _safe_float(
                payload.get("lifecycle", {}).get("regression_rate", 0.0)
                if isinstance(payload.get("lifecycle"), dict)
                else 0.0,
                0.0,
            ),
            "retired_causal_rules": len(retired_causal),
            "archived_path": str(archive_path) if archive_path else "",
            "reason": reason,
        }
        if retire_file or retired_causal:
            if args.dry_run:
                dry_run_candidates.append(event)
            else:
                _append_jsonl(report_path, event)
        elif args.dry_run:
            dry_run_candidates.append(event)

    print(f"retired_files={retired_files}")
    print(f"retired_causal_rules={retired_causal_total}")
    if args.dry_run:
        print("dry_run=true")
        print(json.dumps({"candidates": dry_run_candidates}, ensure_ascii=False, indent=2))
    else:
        print(f"report_jsonl={report_path}")
    print(f"archive_dir={archive_dir}")


if __name__ == "__main__":
    main()
