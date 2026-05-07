from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.observation.local_observer_v01 import (
    DEFAULT_OUT_JSON,
    DEFAULT_OUT_MD,
    DEFAULT_PHASE_DOC,
    build_from_paths_v01,
    write_local_observer_outputs_v01,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run local_observer_v01 PoC")
    parser.add_argument("--phase-doc", default=str(DEFAULT_PHASE_DOC))
    parser.add_argument("--state-json", default="")
    parser.add_argument("--latest-log-jsonl", default="")
    parser.add_argument("--out-json", default=str(DEFAULT_OUT_JSON))
    parser.add_argument("--out-md", default=str(DEFAULT_OUT_MD))
    parser.add_argument("--print-summary", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    state_path = Path(args.state_json) if str(args.state_json).strip() else None
    latest_log_path = Path(args.latest_log_jsonl) if str(args.latest_log_jsonl).strip() else None
    summary = build_from_paths_v01(
        phase_doc_path=Path(args.phase_doc),
        state_path=state_path,
        latest_log_path=latest_log_path,
    )
    write_local_observer_outputs_v01(
        summary,
        out_json=Path(args.out_json),
        out_md=Path(args.out_md),
    )
    if args.print_summary:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(
            "local_observer_written="
            f"{Path(args.out_json).as_posix()} current_status={summary['current_status']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
