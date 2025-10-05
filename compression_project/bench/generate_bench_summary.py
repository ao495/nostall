#!/usr/bin/env python3
"""
bench/generate_bench_summary.py

This script runs a benchmark across multiple compression modes on a given
input file, collects detailed per-record statistics, and generates summary
reports, plots, and detailed breakdowns.

It has been refactored to use the modular summarization functions from
`utils.summary_utils`.
"""

import sys
import time
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

# --- Project Path Setup ---
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from compression_cli import MODE_FUNCTIONS
from utils.summary_utils import summarize_with_clean_flag, summarize_ai_stats

# --- Main Functions ---

def collect_mode_records(
    mode: str,
    input_lines: list[str],
) -> list[dict]:
    """Runs a compression mode over input lines and collects detailed records."""
    run_func = MODE_FUNCTIONS[mode]
    needs_ai_markers = {"needs_ai", "ai_needed", "ai_request", "attention_ai"}
    records: list[dict] = []
    for text in input_lines:
        text = text.strip()
        if not text:
            continue
        start_ns = time.perf_counter_ns()
        result = run_func(text)
        elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000
        tags = [str(tag) for tag in result.get("tags", [])]
        try:
            rate_value = float(result.get("rate", 1.0) or 1.0)
        except (TypeError, ValueError):
            rate_value = 1.0
        
        ai_fixed = 1 if "ai_fixed" in tags else 0
        ai_failed = 1 if "ai_failed" in tags else 0
        needs_ai = 1 if (ai_fixed or ai_failed or any(tag in needs_ai_markers for tag in tags)) else 0
        
        records.append(
            {
                "mode": mode,
                "success": bool(result.get("success", False)),
                "rate": rate_value,
                "elapsed_ms": elapsed_ms,
                "tags": tags,
                "needs_ai": needs_ai,
                "ai_fixed": ai_fixed,
                "ai_failed": ai_failed,
            }
        )
    return records

def generate_mode_summary_output(df: pd.DataFrame, bench_dir: Path) -> None:
    """Generates and saves the main summary CSV, TXT, and plots."""
    # Keep output format identical
    df_out = df.copy()
    df_out["success_rate"] = df_out["success_rate"].apply(lambda x: f"{x*100:.2f}%")
    df_out["failure_rate"] = df_out["failure_rate"].apply(lambda x: f"{x*100:.2f}%")
    df_out["return_rate"] = df_out["return_rate"].apply(lambda x: f"{x*100:.2f}%")
    df_out.rename(columns={
        "avg_compression": "平均圧縮率",
        "throughput_rps": "スループット",
    }, inplace=True)

    csv_path = bench_dir / "bench_summary.csv"
    df_out.to_csv(csv_path, index=False, encoding="utf-8-sig")

    text_path = bench_dir / "bench_summary.txt"
    with text_path.open("w", encoding="utf-8") as f:
        f.write("=== Benchmark Summary ===\n\n")
        for _, row in df.iterrows():
            f.write(
                f"[{row['mode']}]\n"
                f"- 成功率: {row['success_rate']*100:.2f}%\n"
                f"- 失敗率: {row['failure_rate']*100:.2f}%\n"
                f"- 戻り率: {row['return_rate']*100:.2f}%\n"
                f"- 平均圧縮率: {row['avg_compression']:.4f}\n"
                f"- スループット: {row['throughput_rps']:.1f} rec/s\n\n"
            )

    print(f"Wrote main summary to {csv_path} and {text_path}")

    # Plotting logic remains the same
    plt.style.use("ggplot")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    df.plot(x="mode", y="success_rate", kind="bar", ax=axes[0], legend=False, title="Success Rate (%)")
    df.plot(x="mode", y="throughput_rps", kind="bar", ax=axes[1], legend=False, title="Throughput (records/sec)")
    plot_path = bench_dir / "bench_summary.png"
    plt.tight_layout()
    plt.savefig(plot_path, dpi=150)
    plt.close(fig)
    print(f"Saved summary plot to {plot_path}")

def generate_ai_summary_output(df: pd.DataFrame, bench_dir: Path) -> None:
    """Generates and saves the AI statistics summary."""
    csv_path = bench_dir / "bench_summary_ai_by_mode.csv"
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")

    extended_txt_path = bench_dir / "bench_summary_extended.txt"
    with extended_txt_path.open("w", encoding="utf-8") as f:
        f.write("--- AI補完統計（モード別） ---")
        for _, row in df.iterrows():
            f.write(
                f"{row['mode']}: requests={row['ai_requests']}, fixed={row['ai_fixed']}, failed={row['ai_failed']}, success_rate={row['ai_success_rate']:.1f}%")
        f.write('\n')
    print(f"Wrote AI summary to {csv_path} and appended to {extended_txt_path}")

def main() -> None:
    """Main function to run the benchmark and generate summaries."""
    bench_dir = PROJECT_DIR / "bench"
    bench_dir.mkdir(exist_ok=True)

    input_path = bench_dir / "input_1000_en_balanced.txt"
    if not input_path.exists():
        raise SystemExit(f"Input file not found: {input_path}")
    
    input_lines = input_path.read_text(encoding="utf-8").splitlines()

    modes_to_test = list(MODE_FUNCTIONS.keys())
    
    all_records = []
    print("Collecting records for all modes...")
    for mode in modes_to_test:
        print(f"  - Running mode: {mode}")
        all_records.extend(collect_mode_records(mode, input_lines=input_lines))
    
    if not all_records:
        raise SystemExit("No records were generated from the benchmark run.")

    # Create a single DataFrame with all detailed results
    main_df = pd.DataFrame(all_records)

    # --- Generate Summaries using the new utility functions ---
    mode_summaries = []
    ai_summaries = []

    print("\nAggregating results...")
    for mode in modes_to_test:
        mode_df = main_df[main_df['mode'] == mode]
        
        # Main summary
        summary = summarize_with_clean_flag(mode_df, mode)
        mode_summaries.append(summary)

        # AI summary (optional task)
        ai_summary = summarize_ai_stats(mode_df, mode)
        ai_summaries.append(ai_summary)

    # --- Create final summary DataFrames ---
    final_summary_df = pd.DataFrame(mode_summaries)
    final_ai_summary_df = pd.DataFrame(ai_summaries)

    # --- Generate Output Files ---
    print("\nGenerating output files...")
    generate_mode_summary_output(final_summary_df, bench_dir)
    generate_ai_summary_output(final_ai_summary_df, bench_dir)

    print("\nBenchmark summary generation complete.")


if __name__ == "__main__":
    main()