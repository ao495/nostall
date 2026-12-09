from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.observation.local_observer_v04 import (
    DEFAULT_ENTRY_LIMIT,
    build_local_observer_v04,
    write_local_observer_outputs_v04,
)
from no_stall.observation.mini_daemon_v01 import DEFAULT_LOG_JSONL


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run local_observer_v04 resume from daemon log")
    parser.add_argument("--daemon-log-jsonl", default=str(DEFAULT_LOG_JSONL))
    parser.add_argument("--entries", type=int, default=DEFAULT_ENTRY_LIMIT)
    parser.add_argument("--out-json", default="")
    parser.add_argument("--out-md", default="")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    summary = build_local_observer_v04(
        daemon_log_path=Path(args.daemon_log_jsonl),
        entry_limit=int(args.entries),
    )
    write_local_observer_outputs_v04(
        summary,
        out_json=Path(args.out_json) if str(args.out_json).strip() else None,
        out_md=Path(args.out_md) if str(args.out_md).strip() else None,
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
