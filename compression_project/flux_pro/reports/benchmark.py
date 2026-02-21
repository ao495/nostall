#!/usr/bin/env python3
"""
benchmark.py

A script to run benchmark tests for different compression modes.
"""

import argparse
import time
import os
import sys
from pathlib import Path
from typing import Callable, Dict, List

# Add project root to sys.path to allow importing modules from the project
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from modes.standard import run_standard
from modes.extreme import run_extreme
from modes.auto import run_auto
from modes.hybrid import run_hybrid
from modes.hybrid_v2 import run_hybrid_v2

MODE_FUNCTIONS: Dict[str, Callable[[str], Dict[str, object]]] = {
    "standard": run_standard,
    "extreme": run_extreme,
    "auto": run_auto,
    "hybrid": run_hybrid,
    "hybrid_v2": run_hybrid_v2,
}

def run_benchmark(lines: List[str], run_func: Callable[[str], Dict[str, object]]) -> Dict[str, float]:
    """Runs a benchmark for a given mode and returns the statistics."""
    start_time = time.perf_counter()
    
    results = []
    for line in lines:
        original = line.rstrip("\n")
        result = run_func(original)
        results.append(result)
        
    end_time = time.perf_counter()
    elapsed = end_time - start_time

    total_records = len(results)
    success_count = sum(1 for r in results if r.get("success"))
    failure_count = total_records - success_count
    return_count = sum(1 for r in results if "return" in r.get("tags", []))
    
    total_rate = sum(r.get("rate", 1.0) for r in results)
    avg_rate = total_rate / total_records if total_records > 0 else 0.0
    
    throughput = total_records / elapsed if elapsed > 0 else 0.0

    return {
        "total_records": total_records,
        "success_count": success_count,
        "failure_count": failure_count,
        "return_count": return_count,
        "avg_rate": avg_rate,
        "throughput": throughput,
        "elapsed_time": elapsed,
    }

def main():
    parser = argparse.ArgumentParser(description="Run benchmark tests for compression modes.")
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to the input text file."
    )
    parser.add_argument(
        "--modes",
        nargs="+",
        choices=list(MODE_FUNCTIONS.keys()),
        default=list(MODE_FUNCTIONS.keys()),
        help="List of modes to test."
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        default=project_root / "logs" / "bench_summary.csv",
        help="Path to save the benchmark summary in CSV format."
    )
    parser.add_argument(
        "--output-txt",
        type=Path,
        default=project_root / "logs" / "bench_summary.txt",
        help="Path to save the benchmark summary in text format."
    )
    args = parser.parse_args()

    try:
        with args.input.open("r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        raise SystemExit(f"Failed to read input file: {e}")

    all_stats = {}
    for mode in args.modes:
        print(f"Running benchmark for mode: {mode}...")
        run_func = MODE_FUNCTIONS[mode]
        stats = run_benchmark(lines, run_func)
        all_stats[mode] = stats
        print(f"Finished in {stats['elapsed_time']:.2f}s.")

    # Write to TXT
    print(f"\nWriting summary to {args.output_txt}...")
    args.output_txt.parent.mkdir(parents=True, exist_ok=True)
    with args.output_txt.open("w", encoding="utf-8") as f:
        f.write("Benchmark Summary\n")
        f.write("=================\n\n")
        for mode, stats in all_stats.items():
            f.write(f"Mode: {mode}\n")
            f.write(f"  - Total Records: {stats['total_records']}\n")
            f.write(f"  - Successes:     {stats['success_count']}\n")
            f.write(f"  - Failures:      {stats['failure_count']}\n")
            f.write(f"  - Returns:       {stats['return_count']}\n")
            f.write(f"  - Avg. Rate:     {stats['avg_rate']:.4f}\n")
            f.write(f"  - Throughput:    {stats['throughput']:.2f} records/sec\n\n")

    # Write to CSV
    print(f"Writing summary to {args.output_csv}...")
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    with args.output_csv.open("w", encoding="utf-8", newline="") as f:
        import csv
        writer = csv.writer(f)
        writer.writerow(["mode", "total_records", "success_rate", "failure_rate", "return_rate", "avg_compression_rate", "throughput_records_per_sec"])
        for mode, stats in all_stats.items():
            total = stats['total_records']
            success_rate = (stats['success_count'] / total * 100) if total > 0 else 0
            failure_rate = (stats['failure_count'] / total * 100) if total > 0 else 0
            return_rate = (stats['return_count'] / total * 100) if total > 0 else 0
            writer.writerow([
                mode,
                total,
                f"{success_rate:.2f}%",
                f"{failure_rate:.2f}%",
                f"{return_rate:.2f}%",
                f"{stats['avg_rate']:.4f}",
                f"{stats['throughput']:.2f}",
            ])

    print("\nBenchmark finished.")

if __name__ == "__main__":
    main()
