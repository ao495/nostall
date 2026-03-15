#!/usr/bin/env python3
"""LAW-001 dashboard: detect green status with zero operations."""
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


def evaluate_law001(data: Dict[str, Any], threshold: float) -> Dict[str, Any]:
    success_rate = float(data.get("success_rate", 0.0) or 0.0)
    test_results = data.get("test_results", [])
    total_operations = 0
    if isinstance(test_results, list):
        for item in test_results:
            if not isinstance(item, dict):
                continue
            result = item.get("result")
            if not isinstance(result, dict):
                continue
            stats = result.get("statistics")
            if not isinstance(stats, dict):
                continue
            total_operations += int(stats.get("total_operations", 0) or 0)
    matched = bool(success_rate >= threshold and total_operations == 0)
    message = (
        "LAW-001 matched: green status detected with zero operations."
        if matched
        else "LAW-001 not matched."
    )
    return {
        "law_id": "LAW-001",
        "success_rate": round(success_rate, 6),
        "success_threshold": threshold,
        "total_operations": total_operations,
        "matched": matched,
        "input_summary": {
            "success_rate": round(success_rate, 6),
            "total_operations": total_operations,
        },
        "message": message,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-json", default="", help="integration_test_*.json path")
    parser.add_argument("--threshold", type=float, default=0.9)
    parser.add_argument("--batch-id", default="P0-batch-2026-03-15")
    parser.add_argument("--ticket-id", default="TICKET-002")
    parser.add_argument("--output-json", default="artifacts/law001_dashboard_last.json")
    parser.add_argument("--output-md", default="artifacts/law001_dashboard_last.md")
    args = parser.parse_args()

    src = Path(args.input_json) if args.input_json else _find_latest_integration_test()
    payload = _read_json(src)
    result = evaluate_law001(payload, args.threshold)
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

    status = "GREEN_WITHOUT_OPERATIONS" if row["matched"] else "NORMAL"
    md = "\n".join(
        [
            "# LAW-001 Dashboard Snapshot",
            "",
            f"- evaluated_at: `{row['evaluated_at']}`",
            f"- source: `{row['source']}`",
            f"- status: `{status}`",
            f"- success_rate: `{row['success_rate']}`",
            f"- total_operations: `{row['total_operations']}`",
            f"- threshold: `{row['success_threshold']}`",
        ]
    )
    out_md = Path(args.output_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(md + "\n", encoding="utf-8")

    print(
        f"LAW-001 dashboard: matched={row['matched']} "
        f"success_rate={row['success_rate']} total_operations={row['total_operations']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
