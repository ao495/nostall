from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from no_stall.research.sensors.scheduler_enqueue_record_schema_v01 import (
    SchedulerEnqueueSummary,
    validate_enqueue_summary,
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


def _get_metric(parsed: dict[str, str], key: str) -> str | None:
    if key in parsed:
        return parsed[key]
    suffix = f" {key}"
    for k, v in parsed.items():
        if k.endswith(suffix):
            return v
    return None


def _run_v05(*args: str) -> tuple[int, dict[str, str], str]:
    repo_root = Path(__file__).resolve().parents[1]
    script = repo_root / "no_stall" / "research" / "sensors" / "run_sensor_action_queue_scheduler_poc_v05.py"
    completed = subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        cwd=repo_root,
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    return completed.returncode, _parse_kv(output), output


def test_enqueue_summary_rejects_invalid_runtime_mode() -> None:
    summary = SchedulerEnqueueSummary(
        run_id="run-test",
        processed=1,
        accepted=1,
        skipped=0,
        failed=0,
        written_queue_count=1,
        loaded_queue_count=1,
        runtime_mode="invalid-mode",
    )
    errors = validate_enqueue_summary(summary)
    assert "invalid_runtime_mode" in errors


def test_v05_normal_mode_contract() -> None:
    code, parsed, output = _run_v05()
    assert code == 0, output
    assert _get_metric(parsed, "runtime_mode") == "normal"
    assert _get_metric(parsed, "enqueue_runtime_mode") == "normal"
    assert _get_metric(parsed, "total_demos_ok") == "4/4"
    assert _get_metric(parsed, "written_queue_count") == _get_metric(parsed, "accepted")
    assert _get_metric(parsed, "loaded_queue_count") == _get_metric(parsed, "accepted")


def test_v05_dry_run_mode_contract() -> None:
    code, parsed, output = _run_v05("--runtime-mode=dry-run")
    assert code == 0, output
    assert _get_metric(parsed, "runtime_mode") == "dry-run"
    assert _get_metric(parsed, "enqueue_runtime_mode") == "dry-run"
    assert _get_metric(parsed, "total_demos_ok") == "4/4"
    assert _get_metric(parsed, "written_queue_count") == "0"
    assert _get_metric(parsed, "loaded_queue_count") == "0"


def test_v05_replay_mode_contract() -> None:
    code, parsed, output = _run_v05("--runtime-mode=replay")
    assert code == 0, output
    assert _get_metric(parsed, "runtime_mode") == "replay"
    assert _get_metric(parsed, "enqueue_runtime_mode") == "replay"
    assert _get_metric(parsed, "total_demos_ok") == "4/4"
    assert int(_get_metric(parsed, "processed") or "0") > 6
    assert int(_get_metric(parsed, "skipped") or "0") > 0
