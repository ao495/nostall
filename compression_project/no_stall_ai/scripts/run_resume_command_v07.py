from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.observation.local_observer_v04 import DEFAULT_ENTRY_LIMIT
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL
from no_stall.observation.resume_command_v02 import DEFAULT_FIXED_MEMO_DIR, DEFAULT_HANDOFF_REPORT
from no_stall.observation.resume_command_v07 import (
    build_resume_command_v07,
    limit_refresh_steps_v07,
    render_explain_v07,
    render_human_summary_v07,
    render_oneline_v07,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Resume with human-readable summary")
    parser.add_argument("--daemon-log-jsonl", default=str(DEFAULT_LOG_JSONL))
    parser.add_argument("--handoff-report", default=str(DEFAULT_HANDOFF_REPORT))
    parser.add_argument("--fixed-memo-dir", default=str(DEFAULT_FIXED_MEMO_DIR))
    parser.add_argument("--entries", type=int, default=DEFAULT_ENTRY_LIMIT)
    parser.add_argument("--pretty", action="store_true")
    parser.add_argument("--explain", action="store_true")
    parser.add_argument("--oneline", action="store_true")
    parser.add_argument("--max-steps", type=int, default=None)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    summary = build_resume_command_v07(
        root_path=ROOT,
        daemon_log_path=Path(args.daemon_log_jsonl),
        handoff_report_path=Path(args.handoff_report),
        fixed_memo_dir=Path(args.fixed_memo_dir),
        entry_limit=int(args.entries),
    )
    output = limit_refresh_steps_v07(summary, args.max_steps)
    if args.oneline:
        print(render_oneline_v07(output))
    if args.pretty:
        print(render_human_summary_v07(output))
    if args.explain:
        print(render_explain_v07(output))
    print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
