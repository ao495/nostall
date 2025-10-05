"""
Simple benchmark script for the compression API.

This script reads the mini dataset from ``bench/mini_50.txt`` and sends
each line to the local FastAPI server running in api_server.py via
HTTP.  It measures the number of successful responses, the average
compression rate, and the throughput in records per second.

Usage:

    python3 bench/api_test.py [--url http://127.0.0.1:8000] [--api_key KEY]

If not provided, the URL defaults to ``http://127.0.0.1:8000`` and
the API key defaults to ``testkey123``.
"""

from __future__ import annotations

import argparse
import time
import requests
from pathlib import Path


def run_benchmark(url: str, api_key: str, input_path: Path) -> None:
    # Read input lines
    try:
        with input_path.open("r", encoding="utf-8") as f:
            lines = [line.rstrip("\n") for line in f]
    except Exception as e:
        print(f"Failed to read {input_path}: {e}")
        return
    total = len(lines)
    if total == 0:
        print("No input lines found.")
        return
    success_count = 0
    rate_sum = 0.0
    start = time.perf_counter()
    for line in lines:
        data = {"text": line}
        try:
            resp = requests.post(
                url.rstrip("/") + "/compress",
                json=data,
                headers={"x-api-key": api_key},
                timeout=10,
            )
        except Exception as exc:
            print(f"Request failed: {exc}")
            continue
        if resp.status_code != 200:
            print(f"Error {resp.status_code}: {resp.text}")
            continue
        try:
            result = resp.json()
        except Exception:
            continue
        if result.get("success"):
            success_count += 1
        try:
            rate_sum += float(result.get("rate", 0.0) or 0.0)
        except Exception:
            pass
    elapsed = time.perf_counter() - start
    throughput = (total / elapsed) if elapsed > 0 else 0.0
    avg_rate = (rate_sum / total) if total else 0.0
    print(f"Total: {total}")
    print(f"Success: {success_count} ({(success_count/total*100):.2f}%)")
    print(f"Average compression rate: {avg_rate:.4f}")
    print(f"Throughput: {throughput:.2f} records/sec")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compression API benchmark")
    parser.add_argument(
        "--url",
        type=str,
        default="http://127.0.0.1:8000",
        help="Base URL of the API server",
    )
    parser.add_argument(
        "--api_key",
        type=str,
        default="testkey123",
        help="API key to authenticate requests",
    )
    args = parser.parse_args()
    run_benchmark(args.url, args.api_key, Path("bench/mini_50.txt"))


if __name__ == "__main__":
    main()