#!/usr/bin/env python3
"""Run P0 law batch (LAW-001/002/003) and build one summary artifact."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


LAW_REFERENCE_META: Dict[str, Dict[str, str]] = {
    "LAW-001": {
        "discovery_id": "DSC-001",
        "promotion_state": "promoted_to_law",
        "ticket_id": "TICKET-002",
    },
    "LAW-002": {
        "discovery_id": "DSC-003",
        "promotion_state": "promoted_to_law",
        "ticket_id": "TICKET-001",
    },
    "LAW-003": {
        "discovery_id": "DSC-002",
        "promotion_state": "promoted_to_law",
        "ticket_id": "TICKET-003",
    },
}


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _run(cmd: List[str]) -> int:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
    return proc.returncode


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch-id", default="P0-batch-2026-03-15")
    parser.add_argument("--law001-input-json", default="")
    parser.add_argument("--law002-input-json", default="")
    parser.add_argument("--law003-input-json", default="artifacts/after_merge_heal.json")
    parser.add_argument("--law001-output-json", default="artifacts/law001_dashboard_last.json")
    parser.add_argument("--law001-output-md", default="artifacts/law001_dashboard_last.md")
    parser.add_argument("--law002-output-json", default="artifacts/law002_monitor_last.json")
    parser.add_argument("--law002-append-jsonl", default="artifacts/law_monitor_events.jsonl")
    parser.add_argument("--law003-output-json", default="artifacts/law003_alert_last.json")
    parser.add_argument("--law003-append-jsonl", default="artifacts/law_alert_events.jsonl")
    parser.add_argument("--output-json", default="artifacts/p0_batch_last.json")
    parser.add_argument("--output-md", default="artifacts/p0_batch_last.md")
    parser.add_argument("--append-history-jsonl", default="artifacts/p0_batch_history.jsonl")
    args = parser.parse_args()

    commands = []
    law002_cmd = [
        sys.executable,
        "scripts/run_law002_monitor_v01.py",
        "--batch-id",
        args.batch_id,
        "--ticket-id",
        "TICKET-001",
        "--output-json",
        args.law002_output_json,
        "--append-jsonl",
        args.law002_append_jsonl,
    ]
    if args.law002_input_json:
        law002_cmd += ["--input-json", args.law002_input_json]
    commands.append(law002_cmd)

    law001_cmd = [
        sys.executable,
        "scripts/run_law001_dashboard_v01.py",
        "--batch-id",
        args.batch_id,
        "--ticket-id",
        "TICKET-002",
        "--output-json",
        args.law001_output_json,
        "--output-md",
        args.law001_output_md,
    ]
    if args.law001_input_json:
        law001_cmd += ["--input-json", args.law001_input_json]
    commands.append(law001_cmd)

    law003_cmd = [
        sys.executable,
        "scripts/run_law003_alert_v01.py",
        "--batch-id",
        args.batch_id,
        "--ticket-id",
        "TICKET-003",
        "--input-json",
        args.law003_input_json,
        "--output-json",
        args.law003_output_json,
        "--append-jsonl",
        args.law003_append_jsonl,
    ]
    commands.append(law003_cmd)

    status = 0
    for cmd in commands:
        rc = _run(cmd)
        if rc != 0:
            status = 1

    rows = [
        _read_json(Path(args.law002_output_json)),
        _read_json(Path(args.law001_output_json)),
        _read_json(Path(args.law003_output_json)),
    ]
    rows = [r for r in rows if r]
    for row in rows:
        law_id = str(row.get("law_id", ""))
        ref_meta = LAW_REFERENCE_META.get(law_id, {})
        if ref_meta:
            # Discovery lineage is reference metadata; keep evaluation result fields untouched.
            row["discovery_id"] = ref_meta.get("discovery_id")
            row["promotion_state"] = ref_meta.get("promotion_state")
            row["ticket_id"] = row.get("ticket_id") or ref_meta.get("ticket_id")

    matched = [r for r in rows if r.get("matched") is True]

    now = datetime.now(timezone.utc).isoformat()
    summary = {
        "batch_id": args.batch_id,
        "evaluated_at": now,
        "total_laws": len(rows),
        "matched_count": len(matched),
        "matched_laws": [r.get("law_id") for r in matched],
        "artifacts": {
            "law001_json": args.law001_output_json,
            "law001_md": args.law001_output_md,
            "law002_json": args.law002_output_json,
            "law002_events_jsonl": args.law002_append_jsonl,
            "law003_json": args.law003_output_json,
            "law003_events_jsonl": args.law003_append_jsonl,
            "batch_json": args.output_json,
            "batch_md": args.output_md,
        },
        "results": rows,
    }

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# P0 Batch Summary",
        "",
        f"- batch_id: `{summary['batch_id']}`",
        f"- evaluated_at: `{summary['evaluated_at']}`",
        f"- matched_count: `{summary['matched_count']}` / `{summary['total_laws']}`",
        f"- matched_laws: `{', '.join(summary['matched_laws']) if summary['matched_laws'] else 'none'}`",
        "",
        "## Results",
    ]
    for r in rows:
        lines.append(f"- `{r.get('law_id', 'unknown')}` matched=`{r.get('matched')}` message=`{r.get('message', '')}`")

    out_md = Path(args.output_md)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    history_path = Path(args.append_history_jsonl)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(summary, ensure_ascii=False) + "\n")

    print(
        f"P0 batch done: batch_id={summary['batch_id']} "
        f"matched={summary['matched_count']}/{summary['total_laws']}"
    )
    return status


if __name__ == "__main__":
    raise SystemExit(main())
