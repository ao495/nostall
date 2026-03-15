#!/usr/bin/env python3
"""LAW-002 monitor: failed_ratio high and skipped is zero."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _find_latest_integration_test() -> Path:
    base = Path("logs/factory_tests")
    candidates = sorted(base.glob("integration_test_*.json"), key=lambda p: p.stat().st_mtime)
    if not candidates:
        raise FileNotFoundError("integration_test_*.json not found under logs/factory_tests")
    return candidates[-1]


def evaluate_law002(data: Dict[str, Any], threshold: float) -> Dict[str, Any]:
    failed = int(data.get("failed", 0) or 0)
    total_tests = int(data.get("total_tests", 0) or 0)
    skipped = int(data.get("skipped", 0) or 0)
    failed_ratio = (failed / total_tests) if total_tests > 0 else 0.0
    matched = bool(total_tests > 0 and failed_ratio >= threshold and skipped == 0)
    matched = bool(total_tests > 0 and failed_ratio >= threshold and skipped == 0)
    message = (
        "LAW-002 matched: high failure ratio with no skipped tests."
        if matched
        else "LAW-002 not matched."
    )
    return {
        "law_id": "LAW-002",
        "failed": failed,
        "total_tests": total_tests,
        "skipped": skipped,
        "failed_ratio": round(failed_ratio, 6),
        "threshold": threshold,
        "matched": matched,
        "input_summary": {
            "failed": failed,
            "total_tests": total_tests,
            "skipped": skipped,
            "failed_ratio": round(failed_ratio, 6),
        },
        "message": message,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-json", default="", help="integration_test_*.json path")
    parser.add_argument("--threshold", type=float, default=0.3)
    parser.add_argument("--batch-id", default="P0-batch-2026-03-15")
    parser.add_argument("--ticket-id", default="TICKET-001")
    parser.add_argument("--output-json", default="artifacts/law002_monitor_last.json")
    parser.add_argument("--append-jsonl", default="artifacts/law_monitor_events.jsonl")
    args = parser.parse_args()

    src = Path(args.input_json) if args.input_json else _find_latest_integration_test()
    payload = _read_json(src)
    result = evaluate_law002(payload, args.threshold)
    evaluated_at = datetime.now(timezone.utc).isoformat()
    row = {
        "ts": evaluated_at,
        "evaluated_at": evaluated_at,
        "batch_id": args.batch_id,
        "ticket_id": args.ticket_id,
        "source": str(src).replace("\\", "/"),
        **result,
    }

    output_json = Path(args.output_json)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")

    output_jsonl = Path(args.append_jsonl)
    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with output_jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(
        f"LAW-002 monitor: matched={row['matched']} failed_ratio={row['failed_ratio']} "
        f"failed={row['failed']} total={row['total_tests']} skipped={row['skipped']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
