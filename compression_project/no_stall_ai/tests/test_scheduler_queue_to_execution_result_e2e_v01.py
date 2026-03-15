from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from no_stall.research.sensors.scheduler_execution_manifest_writer_v01 import (
    load_execution_manifests,
)


def _parse_kv(output: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in output.splitlines():
        line = line.strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        parsed[key.strip()] = value.strip()
    return parsed


def _run_runner(*args: str) -> tuple[int, dict[str, str], str]:
    repo_root = Path(__file__).resolve().parents[1]
    script = (
        repo_root
        / "no_stall"
        / "research"
        / "sensors"
        / "run_scheduler_queue_to_execution_result_v01.py"
    )
    completed = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    return completed.returncode, _parse_kv(output), output


def test_runner_normal_mode_writes_execution_results() -> None:
    code, parsed, output = _run_runner("--runtime-mode=normal")
    assert code == 0, output
    assert parsed.get("runtime_mode") == "normal"
    assert parsed.get("seeded_count") == "3"
    assert parsed.get("consumer_processed") == "3"
    assert parsed.get("consumer_evaluated") == "1"
    assert parsed.get("consumer_skipped") == "1"
    assert parsed.get("consumer_failed") == "1"
    assert parsed.get("executor_processed") == "3"
    assert parsed.get("executor_executed") == "1"
    assert parsed.get("executor_skipped") == "2"
    assert parsed.get("executor_failed") == "0"
    assert parsed.get("result_processed") == "3"
    assert parsed.get("result_written") == "3"
    assert parsed.get("result_skipped_non_persistent_mode") == "0"
    assert parsed.get("result_failed_validation") == "0"
    assert parsed.get("demo_ok") == "True"


def test_runner_dry_run_mode_does_not_write_execution_results() -> None:
    code, parsed, output = _run_runner("--runtime-mode=dry-run")
    assert code == 0, output
    assert parsed.get("runtime_mode") == "dry-run"
    assert parsed.get("seeded_count") == "3"
    assert parsed.get("consumer_processed") == "3"
    assert parsed.get("consumer_evaluated") == "1"
    assert parsed.get("consumer_skipped") == "1"
    assert parsed.get("consumer_failed") == "1"
    assert parsed.get("executor_processed") == "3"
    assert parsed.get("executor_executed") == "0"
    assert parsed.get("executor_skipped") == "3"
    assert parsed.get("executor_failed") == "0"
    assert parsed.get("result_processed") == "3"
    assert parsed.get("result_written") == "0"
    assert parsed.get("result_skipped_non_persistent_mode") == "3"
    assert parsed.get("result_failed_validation") == "0"
    assert parsed.get("demo_ok") == "True"


def test_runner_writes_manifest_when_manifest_path_given(tmp_path: Path) -> None:
    manifest_path = tmp_path / "execution_manifest.ndjson"
    code, parsed, output = _run_runner(
        "--runtime-mode=normal",
        f"--manifest-path={manifest_path}",
    )
    assert code == 0, output
    assert parsed.get("demo_ok") == "True"
    manifests = load_execution_manifests(manifest_path)
    assert len(manifests) == 1
    manifest = manifests[0]
    assert manifest.runtime_mode == "normal"
    assert manifest.seeded_count == 3
    assert manifest.consumer_processed == 3
    assert manifest.executor_processed == 3
    assert manifest.result_processed == 3
    assert manifest.result_written == 3
    assert manifest.demo_ok is True
