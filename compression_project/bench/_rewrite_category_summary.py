from pathlib import Path

path = Path("bench/generate_bench_summary.py")
text = path.read_text(encoding="utf-8")
start_marker = "def generate_category_summary("
end_marker = "\n\n\ndef main() -> None:\n"
start = text.find(start_marker)
if start == -1:
    raise SystemExit('start marker not found')
end = text.find(end_marker, start)
if end == -1:
    raise SystemExit('end marker not found')

replacement = r"""def generate_category_summary(
    available_modes: list[str],
    input_lines: list[str],
    bench_dir: Path,
) -> None:
    if not input_lines:
        return

    categories = [classify_category(line) for line in input_lines]

    category_records: list[dict] = []
    for mode in available_modes:
        category_records.extend(
            collect_mode_records(
                mode,
                categories=categories,
                input_lines=input_lines,
            )
        )

    if not category_records:
        return

    category_df = pd.DataFrame(category_records)

    category_mode_summary = (
        category_df
        .groupby(["mode", "category"], as_index=False)
        .agg(
            total=("success", "size"),
            success_rate=("success", "mean"),
            avg_compression=("rate", "mean"),
            elapsed_ms=("elapsed_ms", "sum"),
            needs_ai=("needs_ai", "sum"),
            ai_fixed=("ai_fixed", "sum"),
            ai_failed=("ai_failed", "sum"),
        )
    )
    category_mode_summary["failure_rate"] = 1.0 - category_mode_summary["success_rate"]

    elapsed_seconds = category_mode_summary["elapsed_ms"] / 1000.0
    throughput = pd.Series(0.0, index=category_mode_summary.index)
    valid_mask = elapsed_seconds > 0
    throughput.loc[valid_mask] = category_mode_summary.loc[valid_mask, "total"] / elapsed_seconds.loc[valid_mask]
    category_mode_summary["throughput_rps"] = throughput
    category_mode_summary = category_mode_summary.drop(columns=["elapsed_ms"])

    for col in ["needs_ai", "ai_fixed", "ai_failed", "total"]:
        category_mode_summary[col] = category_mode_summary[col].astype(int)

    def compute_mode_ai_success(row: pd.Series) -> float:
        needs = row["needs_ai"]
        if not needs:
            return 0.0
        return (row["ai_fixed"] / needs) * 100.0

    category_mode_summary["ai_success_rate"] = category_mode_summary.apply(compute_mode_ai_success, axis=1)

    category_mode_summary = (
        category_mode_summary
        [
            "mode",
            "category",
            "total",
            "success_rate",
            "failure_rate",
            "avg_compression",
            "throughput_rps",
            "needs_ai",
            "ai_fixed",
            "ai_failed",
            "ai_success_rate",
        ]
        .sort_values(["mode", "category"])
        .reset_index(drop=True)
    )

    cat_csv_path = bench_dir / "bench_summary_en_balanced_by_category.csv"
    category_mode_summary.to_csv(cat_csv_path, index=False)

    cat_text_path = bench_dir / "bench_summary_en_balanced_by_category.txt"
    with cat_text_path.open("w", encoding="utf-8") as f:
        f.write("=== 英語1000件 Balanced カテゴリ別サマリー ===\\n\\n")
        for _, row in category_mode_summary.iterrows():
            f.write(
                f"[{row['mode']} / {row['category']}]\\n"
                f"- 件数: {row['total']}\\n"
                f"- 成功率: {row['success_rate']*100:.2f}%\\n"
                f"- 失敗率: {row['failure_rate']*100:.2f}%\\n"
                f"- 平均圧縮率: {row['avg_compression']:.3f}\\n"
                f"- スループット: {row['throughput_rps']:.1f} rec/s\\n"
                f"- AI補完: needs {row['needs_ai']}, fixed {row['ai_fixed']}, failed {row['ai_failed']}, 成功率 {row['ai_success_rate']:.2f}%\\n\\n"
            )

    print(f"Saved category summary to {cat_csv_path}")
    print(f"Saved category text summary to {cat_text_path}")

    category_aggregate = (
        category_df
        .groupby("category", as_index=False)
        .agg(
            total=("success", "size"),
            success_rate=("success", "mean"),
            avg_compression=("rate", "mean"),
            elapsed_ms=("elapsed_ms", "sum"),
            needs_ai=("needs_ai", "sum"),
            ai_fixed=("ai_fixed", "sum"),
            ai_failed=("ai_failed", "sum"),
        )
    )
    category_aggregate["failure_rate"] = 1.0 - category_aggregate["success_rate"]

    agg_elapsed_seconds = category_aggregate["elapsed_ms"] / 1000.0
    agg_throughput = pd.Series(0.0, index=category_aggregate.index)
    agg_valid = agg_elapsed_seconds > 0
    agg_throughput.loc[agg_valid] = category_aggregate.loc[agg_valid, "total"] / agg_elapsed_seconds.loc[agg_valid]
    category_aggregate["throughput_rps"] = agg_throughput
    category_aggregate = category_aggregate.drop(columns=["elapsed_ms"])

    for col in ["needs_ai", "ai_fixed", "ai_failed", "total"]:
        category_aggregate[col] = category_aggregate[col].astype(int)

    def compute_aggregate_ai_success(row: pd.Series) -> float:
        needs = row["needs_ai"]
        if not needs:
            return 0.0
        return (row["ai_fixed"] / needs) * 100.0

    category_aggregate["ai_success_rate"] = category_aggregate.apply(compute_aggregate_ai_success, axis=1)

    best_success_idx = category_mode_summary.groupby("category")["success_rate"].idxmax()
    best_success = category_mode_summary.loc[best_success_idx, ["category", "mode", "success_rate"]]
    best_success = best_success.rename(columns={"mode": "top_success_mode", "success_rate": "top_success_rate"})

    best_compression_idx = category_mode_summary.groupby("category")["avg_compression"].idxmin()
    best_compression = category_mode_summary.loc[best_compression_idx, ["category", "mode", "avg_compression"]]
    best_compression = best_compression.rename(columns={"mode": "top_compression_mode", "avg_compression": "top_compression_value"})

    category_aggregate = category_aggregate.merge(best_success, on="category", how="left")
    category_aggregate = category_aggregate.merge(best_compression, on="category", how="left")

    category_aggregate = (
        category_aggregate
        [
            "category",
            "total",
            "success_rate",
            "failure_rate",
            "avg_compression",
            "throughput_rps",
            "needs_ai",
            "ai_fixed",
            "ai_failed",
            "ai_success_rate",
            "top_success_mode",
            "top_success_rate",
            "top_compression_mode",
            "top_compression_value",
        ]
        .sort_values("category")
        .reset_index(drop=True)
    )

    extended_csv_path = bench_dir / "bench_summary_extended.csv"
    category_aggregate.to_csv(extended_csv_path, index=False)

    extended_txt_path = bench_dir / "bench_summary_extended.txt"
    with extended_txt_path.open("w", encoding="utf-8") as f:
        f.write("=== 英語1000件 Balanced カテゴリ別要約 (成功率と圧縮率の傾向) ===\\n\\n")
        for _, row in category_aggregate.iterrows():
            f.write(
                f"[{row['category']}]\\n"
                f"- 合計件数: {row['total']}\\n"
                f"- 平均成功率: {row['success_rate']*100:.2f}% (最高: {row['top_success_mode']} {row['top_success_rate']*100:.2f}%)\\n"
                f"- 平均圧縮率: {row['avg_compression']:.3f} (最小: {row['top_compression_mode']} {row['top_compression_value']:.3f})\\n"
                f"- スループット: {row['throughput_rps']:.1f} rec/s\\n"
                f"- AI補完集計: needs {row['needs_ai']}, fixed {row['ai_fixed']}, failed {row['ai_failed']}, 成功率 {row['ai_success_rate']:.2f}%\\n\\n"
            )

    print(f"Saved extended category summary to {extended_csv_path}")
    print(f"Saved extended category text to {extended_txt_path}")
"""

text = text[:start] + replacement + end_marker + text[end + len(end_marker):]
path.write_text(text, encoding="utf-8")
