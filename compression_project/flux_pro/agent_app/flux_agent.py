"""
Flux Agent
==========

This script acts as the orchestration layer on top of the Flux Finalizer.
It is responsible for invoking the finaliser for the requested phase(s),
retrying on failure, logging agent‑level execution details and forwarding
the aggregated results to the NoStall core via the shared bus file.

Usage examples:

    # Run all phases (analyser, dashboard, report)
    python flux_agent.py --task all

    # Run only the analyser phase
    python flux_agent.py --task analyzer

    # Run report phase with a custom prompt
    python flux_agent.py --task report --prompt "generate final report with insights"

The agent writes its own execution log to ``agent_logs/flux_agent.log`` and
delegates summary and recovery reporting to ``nostall_core.send_report_to_nostall``.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def get_project_root() -> Path:
    """Return the root directory of the compression project.

    The agent resides in ``flux_pro/agent_app``.  The project root is
    therefore two parents up from this file (the directory containing
    ``flux_pro``).  This helper computes that location relative to
    this file.
    """
    return Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description="Flux Agent: orchestrate Flux Finalizer execution")
    parser.add_argument(
        "--task",
        default="all",
        choices=["all", "analyzer", "dashboard", "report"],
        help="Which phase to run: all (default), analyzer, dashboard or report.",
    )
    parser.add_argument(
        "--prompt",
        default=None,
        help="Optional prompt to pass through to the finaliser (PROMPT environment variable)",
    )
    args = parser.parse_args()

    # Compute key paths
    project_root = get_project_root()
    flux_pro_dir = project_root / "flux_pro"
    agent_logs_dir = project_root / "agent_logs"
    agent_logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = agent_logs_dir / "flux_agent.log"

    # Build the command to invoke the Flux Finalizer
    finalizer_path = flux_pro_dir / "agent_app" / "flux_finalizer.py"
    if not finalizer_path.exists():
        raise FileNotFoundError(f"Flux Finalizer not found at {finalizer_path}")

    cmd = [sys.executable, str(finalizer_path), "--run", args.task]
    # Pass the prompt via CLI if provided; flux_finalizer.py will map this into the PROMPT env var
    if args.prompt:
        cmd.extend(["--prompt", args.prompt])

    # Set working directory to the project root to ensure relative imports work
    cwd = project_root

    # Retry execution up to three times
    max_attempts = 3
    attempt = 0
    success = False
    error_message: str | None = None
    start_time = datetime.utcnow()
    while attempt < max_attempts:
        attempt += 1
        print(f"[AGENT] Starting task '{args.task}' (attempt {attempt}/{max_attempts})...")
        # Inherit environment but include PROMPT when provided
        env = os.environ.copy()
        if args.prompt:
            env["PROMPT"] = args.prompt
        try:
            result = subprocess.run(
                cmd,
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=sys.stdout,
                stderr=sys.stderr,
                check=False,
            )
            if result.returncode == 0:
                success = True
                error_message = None
                break
            else:
                error_message = f"Non-zero exit code {result.returncode}"
        except Exception as exc:
            error_message = str(exc)
        # If not successful, print warning and retry after short delay
        print(
            f"[AGENT WARN] Task '{args.task}' failed (attempt {attempt}/{max_attempts})."
            + (f" Error: {error_message}" if error_message else "")
        )
        if attempt < max_attempts:
            # small backoff between retries
            try:
                import time as _time
                _time.sleep(1)
            except Exception:
                pass

    elapsed = (datetime.utcnow() - start_time).total_seconds()

    # Write agent execution log
    try:
        with log_file.open("a", encoding="utf-8") as f:
            f.write(
                f"{datetime.utcnow().isoformat()},task={args.task},attempts={attempt},"
                f"success={success},elapsed={elapsed:.2f},"
                f"error={error_message if error_message else ''}\n"
            )
    except Exception as e:
        print(f"[AGENT WARN] Failed to write agent log: {e}")

    # Attempt to send the report to NoStall via the shared bus
    # Dynamically import nostall_core from the project root
    try:
        sys.path.append(str(project_root))
        import nostall_core  # type: ignore

        print("[AGENT] Sending summary and recovery report to NoStall...")
        try:
            # The send_report_to_nostall function will pick up summary_metrics.json
            # and recovery_report.md relative to the provided base_dir.
            nostall_core.send_report_to_nostall(base_dir=project_root)
            print("[AGENT] Report sent to NoStall shared bus.")
        except Exception as e:
            print(f"[AGENT ERROR] Failed to send report to NoStall: {e}")
    except Exception as import_err:
        print(f"[AGENT WARN] Could not import nostall_core: {import_err}")

    # Summarise outcome to the console
    if success:
        print(f"[AGENT SUCCESS] Task '{args.task}' completed successfully after {attempt} attempts.")
    else:
        print(f"[AGENT ERROR] Task '{args.task}' failed after {attempt} attempts.")


if __name__ == "__main__":
    main()