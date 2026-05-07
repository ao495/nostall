from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.observation.local_observer_v01 import DEFAULT_PHASE_DOC
from no_stall.observation.local_observer_v02 import DEFAULT_REPORT_GLOBS, DEFAULT_STATE_PATHS
from no_stall.observation.local_observer_v03 import (
    build_local_observer_v03,
    write_local_observer_outputs_v03,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run local_observer_v03 change detection")
    parser.add_argument("--phase-doc", default=str(DEFAULT_PHASE_DOC))
    parser.add_argument("--state-json", action="append", default=[])
    parser.add_argument("--report-glob", action="append", default=[])
    parser.add_argument("--previous-latest-report", default="")
    parser.add_argument("--previous-summary-json", default="")
    parser.add_argument("--out-json", default="")
    parser.add_argument("--out-md", default="")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    state_paths = [Path(path) for path in args.state_json] if args.state_json else DEFAULT_STATE_PATHS
    report_globs = args.report_glob if args.report_glob else DEFAULT_REPORT_GLOBS
    previous_summary_path = (
        Path(args.previous_summary_json) if str(args.previous_summary_json).strip() else None
    )
    previous_latest_report = (
        str(args.previous_latest_report).strip() or None
    )
    summary = build_local_observer_v03(
        previous_latest_report_path=previous_latest_report,
        previous_summary_path=previous_summary_path,
        phase_doc_path=Path(args.phase_doc),
        state_paths=state_paths,
        report_globs=report_globs,
    )
    write_local_observer_outputs_v03(
        summary,
        out_json=Path(args.out_json) if str(args.out_json).strip() else None,
        out_md=Path(args.out_md) if str(args.out_md).strip() else None,
    )
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
