#!/usr/bin/env python3
"""LAW-003 alert: all failures recovered by retry, debt remains."""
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


def evaluate_law003(data: Dict[str, Any]) -> Dict[str, Any]:
    summary = data.get("summary", {})
    if not isinstance(summary, dict):
        summary = {}
    failed_total = int(summary.get("failed_total", 0) or 0)
    retry_success = int(summary.get("retry_success", 0) or 0)
    retry_failed = int(summary.get("retry_failed", 0) or 0)
    matched = bool(failed_total > 0 and retry_success == failed_total and retry_failed == 0)
    message = (
        "LAW-003 matched: all failures recovered by retry; investigate retry dependency."
        if matched
        else "LAW-003 not matched."
    )
    return {
        "law_id": "LAW-003",
        "failed_total": failed_total,
        "retry_success": retry_success,
        "retry_failed": retry_failed,
        "matched": matched,
        "input_summary": {
            "failed_total": failed_total,
            "retry_success": retry_success,
            "retry_failed": retry_failed,
        },
        "message": message,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-json", default="artifacts/after_merge_heal.json")
    parser.add_argument("--batch-id", default="P0-batch-2026-03-15")
    parser.add_argument("--ticket-id", default="TICKET-003")
    parser.add_argument("--output-json", default="artifacts/law003_alert_last.json")
    parser.add_argument("--append-jsonl", default="artifacts/law_alert_events.jsonl")
    args = parser.parse_args()

    src = Path(args.input_json)
    payload = _read_json(src)
    result = evaluate_law003(payload)
    evaluated_at = datetime.now(timezone.utc).isoformat()
    row = {
        "ts": evaluated_at,
        "evaluated_at": evaluated_at,
        "batch_id": args.batch_id,
        "ticket_id": args.ticket_id,
        "source": str(src).replace("\\", "/"),
        **result,
    }

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(row, ensure_ascii=False, indent=2), encoding="utf-8")

    if row["matched"]:
        out_jsonl = Path(args.append_jsonl)
        out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with out_jsonl.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(
        f"LAW-003 alert: matched={row['matched']} failed_total={row['failed_total']} "
        f"retry_success={row['retry_success']} retry_failed={row['retry_failed']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
