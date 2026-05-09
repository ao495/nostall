from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.observation.local_observer_v05 import (
    DEFAULT_ENTRY_LIMIT_V05,
    DEFAULT_HANDOFF_REPORT,
    build_local_observer_v05,
)
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Build local observer v05 confidence summary")
    parser.add_argument("--daemon-log-jsonl", default=str(DEFAULT_LOG_JSONL))
    parser.add_argument("--handoff-report", default=str(DEFAULT_HANDOFF_REPORT))
    parser.add_argument("--entries", type=int, default=DEFAULT_ENTRY_LIMIT_V05)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    summary = build_local_observer_v05(
        root_path=ROOT,
        daemon_log_path=Path(args.daemon_log_jsonl),
        handoff_report_path=Path(args.handoff_report),
        entry_limit=int(args.entries),
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
