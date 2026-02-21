"Log analyzer and PDCA cycle tool for no_stall_ai."

import argparse
import json
from datetime import datetime
from pathlib import Path
import sys
import time

# Ensure the project root is importable
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from no_stall.licensing import LicenseManager
from no_stall.logger import StateLogger
from no_stall.router import NoStallRouter
from no_stall.context import ContextMonitor
from no_stall.checkpoints import CheckpointManager
from no_stall.detectors import LoopDetector
from no_stall.policy import SwitchPolicy

from examples.run_sample import DummyAI, DemoScorer

PDCAController = None


def _parse_timestamp(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def analyze(path: Path, *, encryption_key: bytes | None = None) -> dict:
    """Analyze current log and encrypted archives for key metrics."""
    log_path = Path(path)
    total_runs = 0
    looped_runs = 0
    total_score = 0.0
    fail_events = 0
    first_ts: datetime | None = None
    last_ts: datetime | None = None
    compressed_bytes = 0
    uncompressed_bytes = 0

    # Process current log file
    if log_path.exists():
        raw_text = log_path.read_text(encoding="utf-8")
        uncompressed_bytes += len(raw_text.encode("utf-8"))
        compressed_bytes += len(raw_text.encode("utf-8"))  # current log is plaintext
        for entry in StateLogger.iter_events(log_path, encryption_key=encryption_key):
            total_runs, looped_runs, total_score, fail_events, first_ts, last_ts = _process_entry(
                entry,
                total_runs,
                looped_runs,
                total_score,
                fail_events,
                first_ts,
                last_ts,
            )

    # Process rotated archives
    archive_glob = f"{log_path.stem}_*.enc"
    for archive in sorted(log_path.parent.glob(archive_glob)):
        decoded = StateLogger.read_archive_text(archive, encryption_key=encryption_key)
        if not decoded:
            continue
        uncompressed_bytes += len(decoded.encode("utf-8"))
        compressed_bytes += archive.stat().st_size
        for line in decoded.splitlines():
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            total_runs, looped_runs, total_score, fail_events, first_ts, last_ts = _process_entry(
                entry,
                total_runs,
                looped_runs,
                total_score,
                fail_events,
                first_ts,
                last_ts,
            )

    loop_rate = (looped_runs / total_runs) if total_runs else 0.0
    avg_score = (total_score / total_runs) if total_runs else 0.0
    fail_rate = (fail_events / total_runs) if total_runs else 0.0
    compression_ratio = (compressed_bytes / uncompressed_bytes) if uncompressed_bytes else 0.0
    uptime_hours = 0.0
    if first_ts and last_ts and last_ts > first_ts:
        uptime_hours = (last_ts - first_ts).total_seconds() / 3600.0

    return {
        "loop_rate": loop_rate,
        "avg_score": avg_score,
        "run_count": total_runs,
        "fail_rate": fail_rate,
        "compression_ratio": compression_ratio,
        "uptime_hours": uptime_hours,
    }


def _process_entry(
    entry: dict,
    total_runs: int,
    looped_runs: int,
    total_score: float,
    fail_events: int,
    first_ts: datetime | None,
    last_ts: datetime | None,
):
    timestamp = _parse_timestamp(entry.get("timestamp"))
    if timestamp:
        if first_ts is None or timestamp < first_ts:
            first_ts = timestamp
        if last_ts is None or timestamp > last_ts:
            last_ts = timestamp

    event = entry.get("event")
    data = entry.get("data", {})

    if event == "run_end":
        total_runs += 1
        total_score += data.get("score", 0.0)
        if data.get("looping"):
            looped_runs += 1
    elif event in {"system_error", "fail_safe"}:
        fail_events += 1

    return total_runs, looped_runs, total_score, fail_events, first_ts, last_ts


def write_action(path: Path, event: str, data: dict, *, encryption_key: bytes | None = None):
    """Write a PDCA action entry using the encrypted logger."""
    logger = StateLogger(path, encryption_key=encryption_key)
    logger.write(event, data)


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Analyze NoStall AI logs or run a self-tuning PDCA cycle.",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument("--pdca", metavar="PROMPT", help="Run one self-tuning PDCA cycle with the given prompt.")
    parser.add_argument("--auto-pdca", action="store_true", help="Run the fully automated, scheduled PDCA loop.")
    parser.add_argument("--interval", type=int, default=1800, help="Interval in seconds for the auto PDCA cycle.")
    parser.add_argument("--max-no-improve", type=int, default=3, help="Number of cycles with no improvement before pausing.")
    parser.add_argument("--resume-time", type=str, default="02:00", help="Time to resume paused cycles (HH:MM format).")
    parser.add_argument("--log-path", default="nostall_log.enc", help="Path to the encrypted log file to analyze and write to.")
    parser.add_argument("--license-path", default="license.json", help="Path to the license file used for decrypting logs.")

    args = parser.parse_args()

    log_path = Path(args.log_path)
    license_path = Path(args.license_path)
    license_manager = LicenseManager(license_path)
    encryption_key = license_manager.encryption_key

    ai = DummyAI(["This is a response to '{prompt}'"])
    scorer = DemoScorer([0.6, 0.7, 0.8, 0.5, 0.6, 0.7, 0.8, 0.9])
    logger = StateLogger(log_path, encryption_key=encryption_key)
    router = NoStallRouter(
        ai,
        scorer=scorer,
        loop_detector=LoopDetector(),
        switch_policy=SwitchPolicy(),
        context_monitor=ContextMonitor(),
        checkpoint_manager=CheckpointManager(),
        logger=logger,
    )

    if args.auto_pdca:
        from no_stall.auto_pdca import AutoPDCA

        auto_pdca_controller = AutoPDCA(
            router,
            interval_sec=args.interval,
            max_no_improve=args.max_no_improve,
            resume_time=args.resume_time,
        )
        auto_pdca_controller.schedule_loop()

    elif args.pdca:
        global PDCAController
        if PDCAController is None:
            from no_stall.pdca import PDCAController

        pdca_controller = PDCAController(router, log_path=log_path, encryption_key=encryption_key)
        pdca_controller.run_cycle(args.pdca)

    else:
        stats = analyze(log_path, encryption_key=encryption_key)
        print("Log Analysis:")
        print(f"  Total Runs:          {stats['run_count']}")
        print(f"  Average Score:       {stats['avg_score']:.3f}")
        print(f"  Loop Rate:           {stats['loop_rate']:.3f}")
        print(f"  Fail Rate:           {stats['fail_rate']:.3f}")
        print(f"  Compression Ratio:   {stats['compression_ratio']:.3f}")
        print(f"  Uptime (hours):      {stats['uptime_hours']:.2f}")


if __name__ == "__main__":
    main()
