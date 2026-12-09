from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL
from no_stall.observation.mini_daemon_v02 import (
    DEFAULT_STATE_JSON,
    run_mini_daemon_loop_v02,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run mini_daemon_v02 persistent observer loop")
    parser.add_argument("--log-jsonl", default=str(DEFAULT_LOG_JSONL))
    parser.add_argument("--state-json", default=str(DEFAULT_STATE_JSON))
    parser.add_argument("--interval-sec", type=float, default=60.0)
    parser.add_argument("--cycles", type=int, default=1)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    rows = run_mini_daemon_loop_v02(
        log_jsonl=Path(args.log_jsonl),
        state_json=Path(args.state_json),
        interval_seconds=float(args.interval_sec),
        max_cycles=int(args.cycles),
    )
    latest = rows[-1] if rows else {}
    print(json.dumps({"cycles": len(rows), "latest": latest}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
