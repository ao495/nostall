from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


def _to_bool(v: Any) -> bool:
    return bool(v)


def build_history_row(report: Dict[str, Any]) -> Dict[str, Any]:
    global_payload = report.get("global", {}) if isinstance(report, dict) else {}
    flags = global_payload.get("flags", {}) if isinstance(global_payload, dict) else {}
    details = global_payload.get("fuse_details", {}) if isinstance(global_payload, dict) else {}
    dropped = details.get("dropped_views", []) if isinstance(details, dict) else []
    if not isinstance(dropped, list):
        dropped = []
    return {
        "timestamp": report.get("timestamp") or datetime.now(timezone.utc).isoformat(),
        "version": report.get("version", "v0.2"),
        "views_count": len(report.get("views", [])) if isinstance(report.get("views"), list) else 0,
        "global_c_index": float(global_payload.get("global_c_index", 0.0) or 0.0),
        "fallback_used": _to_bool((flags or {}).get("fallback_used", False)),
        "global_instability": _to_bool((flags or {}).get("global_instability", False)),
        "dropped_views_count": len(dropped),
    }


def append_parallel_cycle_history(report_json: str, history_jsonl: str) -> Dict[str, Any]:
    report_path = Path(report_json)
    history_path = Path(history_jsonl)
    if not report_path.exists():
        payload = {
            "status": "skip",
            "reason": "report_not_found",
            "report_json": str(report_path),
            "history_jsonl": str(history_path),
        }
        return payload

    report = json.loads(report_path.read_text(encoding="utf-8"))
    row = build_history_row(report)
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"status": "ok", "history_jsonl": str(history_path), "row": row}


def main() -> int:
    parser = argparse.ArgumentParser(description="Append parallel cycle report into history jsonl")
    parser.add_argument("--report-json", required=True)
    parser.add_argument("--history-jsonl", required=True)
    parser.add_argument("--output-json", default="")
    args = parser.parse_args()

    result = append_parallel_cycle_history(args.report_json, args.history_jsonl)
    if args.output_json:
        out = Path(args.output_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"parallel_cycle_history_status={result.get('status')}")
    print(f"parallel_cycle_history_jsonl={args.history_jsonl}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

