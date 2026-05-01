from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _avg(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def analyze_results(log_file: str | Path) -> dict[str, Any]:
    payload = json.loads(Path(log_file).read_text(encoding="utf-8"))
    rows = payload.get("rows", [])
    if not isinstance(rows, list):
        rows = []

    total_count = len(rows)
    success_count = sum(1 for row in rows if isinstance(row, dict) and row.get("success"))
    scores = [float(row.get("score", 0.0)) for row in rows if isinstance(row, dict)]
    confidences = [float(row.get("confidence", 0.0)) for row in rows if isinstance(row, dict)]

    strategies: dict[str, dict[str, Any]] = {}
    failures: list[dict[str, Any]] = []
    correct_decisions = 0
    wrong_decisions = 0
    suboptimal_decisions = 0
    decision_logs: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        strategy = str(row.get("strategy_name") or "unknown")
        stats = strategies.setdefault(strategy, {"count": 0, "success": 0})
        stats["count"] += 1
        if row.get("success"):
            stats["success"] += 1
        else:
            failures.append(row)
        decision_log = row.get("decision_log", {})
        if isinstance(decision_log, dict) and decision_log:
            decision_logs.append(decision_log)
            judgment = decision_log.get("judgment", {})
            verification = decision_log.get("verification", {})
            score = float(verification.get("score", row.get("score", 0.0)) or 0.0)
            if isinstance(judgment, dict) and judgment.get("decision_correct") and score >= 1.0:
                correct_decisions += 1
            elif row.get("success"):
                suboptimal_decisions += 1
            else:
                wrong_decisions += 1

    return {
        "scenario": payload.get("scenario", ""),
        "dry_run": bool(payload.get("dry_run", False)),
        "total_count": total_count,
        "success_count": success_count,
        "success_rate": success_count / total_count if total_count else 0.0,
        "avg_score": _avg(scores),
        "min_score": min(scores) if scores else 0.0,
        "max_score": max(scores) if scores else 0.0,
        "avg_confidence": _avg(confidences),
        "min_confidence": min(confidences) if confidences else 0.0,
        "max_confidence": max(confidences) if confidences else 0.0,
        "strategies": strategies,
        "failures": failures,
        "decision_log_count": len(decision_logs),
        "decision_correctness": {
            "correct_decisions": correct_decisions,
            "suboptimal_decisions": suboptimal_decisions,
            "wrong_decisions": wrong_decisions,
        },
    }


def print_analysis(analysis: dict[str, Any]) -> None:
    print("[REPAIR RESULTS ANALYSIS]")
    print(f"scenario: {analysis['scenario']}")
    print(f"dry_run: {analysis['dry_run']}")
    print(f"total_runs: {analysis['total_count']}")
    print(
        f"success: {analysis['success_count']}/{analysis['total_count']} "
        f"({analysis['success_rate'] * 100:.1f}%)"
    )
    print(f"avg_score: {analysis['avg_score']:.3f}")
    print(f"min_score: {analysis['min_score']:.3f}")
    print(f"max_score: {analysis['max_score']:.3f}")
    print(f"avg_confidence: {analysis['avg_confidence']:.3f}")
    print(f"min_confidence: {analysis['min_confidence']:.3f}")
    print(f"max_confidence: {analysis['max_confidence']:.3f}")
    print("[STRATEGY BREAKDOWN]")
    for strategy, stats in analysis["strategies"].items():
        rate = stats["success"] / stats["count"] * 100 if stats["count"] else 0.0
        print(f"  {strategy}: {stats['success']}/{stats['count']} ({rate:.1f}%)")
    correctness = analysis["decision_correctness"]
    print("[DECISION CORRECTNESS]")
    print(f"  decision_logs: {analysis['decision_log_count']}")
    print(f"  correct_decisions: {correctness['correct_decisions']}")
    print(f"  suboptimal_decisions: {correctness['suboptimal_decisions']}")
    print(f"  wrong_decisions: {correctness['wrong_decisions']}")
    if analysis["failures"]:
        print("[FAILURES]")
        for row in analysis["failures"]:
            print(
                f"  run={row.get('index')} strategy={row.get('strategy_name')} "
                f"score={row.get('score')} confidence={row.get('confidence')} "
                f"error={row.get('error')}"
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze NoStall repair scenario JSON.")
    parser.add_argument("log_file")
    parser.add_argument("--out-json", default="")
    args = parser.parse_args(argv)

    analysis = analyze_results(args.log_file)
    print_analysis(analysis)
    if args.out_json:
        out_path = Path(args.out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if analysis["success_count"] == analysis["total_count"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
