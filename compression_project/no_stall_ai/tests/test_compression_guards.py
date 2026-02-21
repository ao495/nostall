import json
from pathlib import Path

import pytest


TELEMETRY_FILE = Path("media/telemetry/compression_runs.jsonl")


def load_runs():
    if not TELEMETRY_FILE.exists():
        pytest.skip("No telemetry file yet")
    with TELEMETRY_FILE.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def avg(values):
    return sum(values) / len(values)


def test_markdown_summary_reduction_guard():
    runs = load_runs()
    vals = [
        run["reduction_ratio"]
        for run in runs
        if run.get("compression_mode") == "markdown_summary" and "reduction_ratio" in run
    ]
    if len(vals) < 3:
        pytest.skip("Not enough markdown_summary samples")
    assert avg(vals) >= 0.65


def test_csv_flat_latency_guard():
    runs = load_runs()
    vals = [
        run["elapsed_ms"]
        for run in runs
        if run.get("compression_mode") == "csv_flat" and "elapsed_ms" in run
    ]
    if len(vals) < 3:
        pytest.skip("Not enough csv_flat samples")
    assert avg(vals) <= 300
