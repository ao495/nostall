"""
Flux Pro Finalizer
===================

This script orchestrates the finalisation of the Flux Pro pipeline by
sequentially invoking the different phases of the project (analyser,
dashboard and report generation).  It logs each invocation to a CSV
file, backs up existing source files before running, and collects
outputs into a dedicated directory so that the original data is never
overwritten.

Usage examples:

    # Run all phases with default prompts
    python flux_finalizer.py --run all

    # Run only the analyser with a custom prompt
    python flux_finalizer.py --run analyzer --prompt "optimise analyser_plus and regenerate trend graph"

The script is designed to be robust in the face of failures.  Each
phase is retried up to two times if the subprocess invocation exits
with a non‑zero code.  Each run is recorded in `phase_log.csv` along
with the timestamp, phase, user prompt, output path, status and
elapsed time.

"""

from __future__ import annotations

import argparse
import csv
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
import json
from pathlib import Path
from typing import Dict, List, Optional


import sys
from pathlib import Path

# 親ディレクトリ（compression_project）をモジュールパスに追加
sys.path.append(str(Path(__file__).resolve().parents[2]))


def get_root_dir() -> Path:
    """Return the root directory of the Flux Pro project.

    The finaliser script lives in ``flux_pro/agent_app``.  The project
    root is therefore two parents up from this file (``flux_pro``).
    This helper computes that location relative to this file.
    """
    return Path(__file__).resolve().parents[1]


def ensure_directories(root_dir: Path) -> Dict[str, Path]:
    """Ensure that required directories exist and return relevant paths.

    This function creates the ``output/ai_review`` directory if it
    doesn't already exist.  It also ensures that the log file exists
    (creating it with headers if necessary).  Finally, it returns a
    dictionary of key paths used throughout the script for ease of
    reference.
    """
    phase_log_path = root_dir / "phase_log.csv"
    output_dir = root_dir / "output" / "ai_review"
    output_dir.mkdir(parents=True, exist_ok=True)
    # Initialise the log file with headers if it does not exist
    if not phase_log_path.exists():
        # initialise the phase log with standard columns.  Error messages
        # will be encoded into the result_status field when present.
        with phase_log_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "timestamp",
                "phase",
                "prompt",
                "output_path",
                "result_status",
                "elapsed_time",
            ])
    return {"phase_log": phase_log_path, "output_dir": output_dir}


def run_subprocess(command: List[str], env: Optional[Dict[str, str]] = None) -> tuple[int, str]:
    """Run a subprocess and return its exit code and any error message.

    The subprocess inherits the current environment with any overrides
    provided via the ``env`` parameter.  Standard output and standard
    error are allowed to stream to the calling process so the user
    can see progress in real time.

    Returns
    -------
    Tuple[int, str]
        A tuple containing the subprocess return code and an error
        message.  If the subprocess completes without raising an
        exception, the error message is an empty string.  If an
        exception occurs, the return code is set to 1 and the
        exception message is returned.
    """
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    try:
        result = subprocess.run(
            command,
            env=full_env,
            stdin=subprocess.DEVNULL,
            stdout=sys.stdout,
            stderr=sys.stderr,
            check=False,
        )
        # On successful execution, no error message
        return result.returncode, ""
    except Exception as e:
        err_msg = str(e)
        print(f"[ERROR] Failed to launch subprocess: {err_msg}")
        return 1, err_msg


def backup_file(file_path: Path) -> None:
    """Create a timestamped backup of the given file if it exists.

    The backup is written to the same directory as the original file
    with ``.bak-<timestamp>`` appended to the filename.  If the file
    doesn't exist, nothing is done.
    """
    if file_path.exists():
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        backup_path = file_path.with_suffix(file_path.suffix + f".bak-{timestamp}")
        shutil.copy2(file_path, backup_path)
        print(f"[INFO] Backed up {file_path.name} to {backup_path.name}")


def log_phase(
    log_path: Path,
    phase: str,
    prompt: str,
    output_path: str,
    result_status: str,
    elapsed: float,
) -> None:
    """Append a row to the phase log CSV file.

    Each row records the UTC timestamp (ISO format), phase name,
    prompt used, output path, result status (success/failure) and
    elapsed time in seconds rounded to two decimal places.
    """
    with log_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            datetime.utcnow().isoformat(),
            phase,
            prompt,
            output_path,
            result_status,
            f"{elapsed:.2f}",
        ])


def execute_phase(
    phase: str,
    root_dir: Path,
    output_dir: Path,
    prompt: Optional[str],
    retries: int = 2,
) -> Dict[str, str]:
    """Execute a single phase according to the specified name.

    Parameters
    ----------
    phase: str
        Name of the phase to run ("analyzer", "dashboard", "report").
    root_dir: Path
        The root directory of the Flux Pro project.
    output_dir: Path
        Directory where AI review outputs should be written.
    prompt: Optional[str]
        User-provided prompt to pass into the subprocess via the
        ``PROMPT`` environment variable.
    retries: int, optional
        Number of times to retry the phase on failure (default: 2).

    Returns
    -------
    Dict[str, str]
        A dictionary containing the keys ``status`` ("success" or
        "failure") and ``output_path`` (relative path to the output
        file, if applicable).
    """
    # Map phase names to the commands and source files
    phase_commands = {
        "analyzer": [
            sys.executable,
            "-m",
            "flux_pro.reports.analyzer_plus",
        ],
        "dashboard": [
            sys.executable,
            "-m",
            "flux_pro.dashboard_cli",
        ],
        "report": [
            sys.executable,
            "-m",
            "flux_pro.report_generator",
        ],
    }
    source_files = {
        "analyzer": root_dir / "reports" / "analyzer_plus.py",
        "dashboard": root_dir / "dashboard_cli.py",
        "report": root_dir / "report_generator.py",
    }
    # Determine command and backup file
    cmd = phase_commands.get(phase)
    src_file = source_files.get(phase)
    if cmd is None:
        return {"status": "failure", "output_path": ""}
    # Backup the source file prior to execution
    if src_file:
        backup_file(src_file)
    # Environment variables for the subprocess
    env_overrides = {}
    if prompt:
        env_overrides["PROMPT"] = prompt
    # Determine output filename (phase_ai.py / .md / other)
    suffix_map = {
        "analyzer": ".py",
        "dashboard": ".py",
        "report": ".md",
    }
    out_name = f"{phase}_ai{suffix_map.get(phase, '.txt')}"
    output_path = output_dir / out_name
    # Run the command with retries, capturing error messages and elapsed time
    attempt = 0
    start_time = time.perf_counter()
    status = "failure"
    error_message = ""
    while attempt <= retries:
        attempt += 1
        # Print progress information
        print(f"[INFO] Starting {phase} phase (attempt {attempt}/{retries + 1})...")
        rc, err = run_subprocess(cmd, env=env_overrides)
        # capture the error message if any
        if err:
            error_message = err
        if rc == 0:
            status = "success"
            error_message = ""
            break
        # if no specific error message returned but non-zero exit code
        if not error_message:
            error_message = f"Non-zero exit status: {rc}"
        # show retry or final failure message
        print(
            f"[WARN] {phase} phase exited with code {rc}. Retrying..."
            if attempt <= retries
            else f"[ERROR] {phase} phase failed after {attempt} attempts."
        )
        time.sleep(1)
    elapsed = time.perf_counter() - start_time
    # For demonstration purposes, write a placeholder output file to record that the phase ran
    # If the underlying phase writes its own output, this file can be ignored or overwritten later.
    try:
        if not output_path.exists():
            with output_path.open("w", encoding="utf-8") as f:
                f.write(
                    f"# Placeholder output for {phase} phase executed at {datetime.utcnow().isoformat()}\n"
                )
    except Exception as e:
        print(f"[ERROR] Failed to write placeholder output for {phase}: {e}")
    return {
        "status": status,
        "output_path": str(output_path.relative_to(root_dir)),
        "elapsed": elapsed,
        "error_message": error_message,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Flux Pro Finaliser: automate and log phase execution")
    parser.add_argument(
        "--run",
        default="all",
        choices=["all", "analyzer", "dashboard", "report"],
        help="Select which phase to run. Defaults to 'all'.",
    )
    parser.add_argument(
        "--prompt",
        default=None,
        help="Optional prompt to pass to each phase (via PROMPT environment variable)",
    )
    args = parser.parse_args()

    # Resolve project directories and ensure data dirs exist
    root_dir = get_root_dir()
    paths = ensure_directories(root_dir)
    log_path = paths["phase_log"]
    output_dir = paths["output_dir"]

    # Determine phases to run
    phases: List[str] = []
    if args.run == "all":
        phases = ["analyzer", "dashboard", "report"]
    else:
        phases = [args.run]

    # Run each phase sequentially and collect results
    phase_results: List[Dict[str, object]] = []
    for phase in phases:
        result = execute_phase(
            phase=phase,
            root_dir=root_dir,
            output_dir=output_dir,
            prompt=args.prompt or "",
        )
        phase_results.append({"phase": phase, **result})
        # Log the phase execution, capturing error message
        # Prepare result status for logging: include error message in the status
        if result["status"] == "success":
            log_status = "success"
        else:
            err_msg = result.get("error_message", "")
            log_status = f"failure: {err_msg}" if err_msg else "failure"
        log_phase(
            log_path=log_path,
            phase=phase,
            prompt=args.prompt or "",
            output_path=result["output_path"],
            result_status=log_status,
            elapsed=result.get("elapsed", 0.0),
        )
        # Report status to the console
        if result["status"] == "success":
            print(
                f"[SUCCESS] {phase.capitalize()} phase completed. Output saved to {result['output_path']}"
            )
        else:
            print(
                f"[ERROR] {phase.capitalize()} phase failed. See logs for details. Error: {result.get('error_message', '')}"
            )

    # Compute summary metrics (success rate and average elapsed time)
    total_phases = len(phase_results)
    success_count = sum(1 for r in phase_results if r["status"] == "success")
    total_elapsed = sum(r.get("elapsed", 0.0) for r in phase_results)
    success_rate = success_count / total_phases if total_phases else 0.0
    average_time = total_elapsed / total_phases if total_phases else 0.0
    summary = {"success_rate": success_rate, "average_elapsed": average_time}
    # Write summary_metrics.json into the project root
    summary_path = root_dir / "summary_metrics.json"
    try:
        with summary_path.open("w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(
            f"[INFO] Summary metrics written to {summary_path.relative_to(root_dir)} (success_rate={success_rate:.2f}, average_elapsed={average_time:.2f}s)"
        )
    except Exception as e:
        print(f"[WARN] Failed to write summary metrics: {e}")

    # Generate recovery report Markdown
    report_lines = [
        "# Flux Finalizer Recovery Report",
        f"Date: {datetime.utcnow().isoformat()}",
        "",
        "## Phase Results",
    ]
    for r in phase_results:
        status_line = f"- **{r['phase'].capitalize()}**: {'✅ Success' if r['status']=='success' else '❌ Failure'}"
        status_line += f" (elapsed {r.get('elapsed', 0.0):.2f}s)"
        if r['status'] != 'success':
            err = r.get("error_message", "")
            if err:
                status_line += f", error: {err}"
        report_lines.append(status_line)
    report_lines.append("")
    report_lines.append("### Summary")
    report_lines.append(f"- Success rate: {success_rate:.2f}")
    report_lines.append(f"- Average elapsed time: {average_time:.2f} seconds")
    # Write the report
    report_path = output_dir / "recovery_report.md"
    try:
        with report_path.open("w", encoding="utf-8") as f:
            f.write("\n".join(report_lines))
        print(f"[INFO] Recovery report generated at {report_path.relative_to(root_dir)}")
    except Exception as e:
        print(f"[WARN] Failed to write recovery report: {e}")

    print("[INFO] All selected phases processed.")

from pathlib import Path
from datetime import datetime
import nostall_core

# 実行後レポート送信
# 修正版:
nostall_core.send_report_to_nostall(
    base_dir=Path.cwd()  # これで同じ意味
)
print("[INFO] Report sent to NoStall shared bus.")





if __name__ == "__main__":
    main()