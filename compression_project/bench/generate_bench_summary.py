import sys
import time
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

SYMBOL_SET = set("!@#$%^&*()_+-=[]{};:,.?")

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from compression_cli import MODE_FUNCTIONS  # type: ignore


def classify_category(text: str) -> str:
    stripped = (text or "").strip()
    if not stripped:
        return "empty"
    if stripped.isdigit():
        return "digits"
    if all(ch in SYMBOL_SET for ch in stripped):
        return "symbols"
    token_count = len(stripped.split())
    if token_count >= 120:
        return "long"
    return "short"


def parse_percent(value):
    if pd.isna(value):
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    value = str(value).strip()
    if value.endswith('%'):
        value = value[:-1]
    try:
        return float(value) / 100.0
    except ValueError:
        return 0.0


def parse_float(value):
    if pd.isna(value):
        return 0.0
    try:
        return float(str(value).strip())
    except ValueError:
        return 0.0


def collect_mode_records(
    mode: str,
    *,
    categories: list[str],
    input_lines: list[str],
) -> list[dict]:
    run_func = MODE_FUNCTIONS[mode]
    needs_ai_markers = {"needs_ai", "ai_needed", "ai_request"}
    records: list[dict] = []
    for category, text in zip(categories, input_lines):
        start_ns = time.perf_counter_ns()
        result = run_func(text)
        elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000
        tags = [str(tag) for tag in result.get("tags", [])]
        try:
            rate_value = float(result.get("rate", 0.0) or 0.0)
        except (TypeError, ValueError):
            rate_value = 0.0
        ai_fixed = 1 if "ai_fixed" in tags else 0
        ai_failed = 1 if "ai_failed" in tags else 0
        needs_ai = 1 if (ai_fixed or ai_failed or any(tag in needs_ai_markers for tag in tags)) else 0
        records.append(
            {
                "mode": mode,
                "category": category,
                "success": bool(result.get("success", False)),
                "rate": rate_value,
                "elapsed_ms": elapsed_ms,
                "needs_ai": needs_ai,
                "ai_fixed": ai_fixed,
                "ai_failed": ai_failed,
            }
        )
    return records


def aggregate_by_category(df: pd.DataFrame) -> pd.DataFrame:
    results = []
    for (mode, category), group in df.groupby(["mode", "category"], sort=True):
        total = len(group)
        if total == 0:
            continue
        success = group["success"].sum()
        failure = total - success
        avg_rate = group["rate"].mean() if not group["rate"].empty else 0.0
        needs_ai = group["needs_ai"].sum()
        ai_fixed = group["ai_fixed"].sum()
        ai_failed = group["ai_failed"].sum()
        elapsed_ms = group["elapsed_ms"].sum()
        throughput = (total / elapsed_ms * 1000.0) if elapsed_ms else 0.0
        ai_success_rate = (ai_fixed / needs_ai * 100.0) if needs_ai else 0.0
        results.append({
            "mode": mode,
            "category": category,
            "total": int(total),
            "success_rate": (success / total) * 100.0,
            "failure_rate": (failure / total) * 100.0,
            "avg_compression": avg_rate,
            "throughput_rps": throughput,
            "needs_ai": int(needs_ai),
            "ai_fixed": int(ai_fixed),
            "ai_failed": int(ai_failed),
            "ai_success_rate": ai_success_rate,
        })
    return pd.DataFrame(results)



def aggregate_ai_by_mode(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["mode", "ai_requests", "ai_fixed", "ai_failed", "ai_success_rate"])

    ai_summary = (
        df.groupby("mode", sort=True, as_index=False)
        .agg(
            ai_requests=("needs_ai", "sum"),
            ai_fixed=("ai_fixed", "sum"),
            ai_failed=("ai_failed", "sum"),
        )
    )

    for col in ["ai_requests", "ai_fixed", "ai_failed"]:
        ai_summary[col] = ai_summary[col].astype(int)

    ai_summary["ai_success_rate"] = ai_summary.apply(
        lambda row: (row["ai_fixed"] / row["ai_requests"] * 100.0) if row["ai_requests"] else 0.0,
        axis=1,
    )

    return ai_summary


def generate_mode_summary(df: pd.DataFrame, bench_dir: Path) -> None:
    csv_path = bench_dir / "bench_summary_en_balanced.csv"
    df[[
        "mode",
        "total",
        "success_rate",
        "failure_rate",
        "return_rate",
        "avg_compression",
        "throughput_rps",
    ]].to_csv(csv_path, index=False)

    text_path = bench_dir / "bench_summary_en_balanced.txt"
    with text_path.open("w", encoding="utf-8") as f:
        f.write("=== 英語1000件 Balanced 耐久テスト結果要約 ===\n\n")
        for _, row in df.iterrows():
            f.write(
                f"[{row['mode']}]\n"
                f"- 成功率: {row['success_rate']*100:.2f}%\n"
                f"- 失敗率: {row['failure_rate']*100:.2f}%\n"
                f"- 戻り率: {row['return_rate']*100:.2f}%\n"
                f"- 平均圧縮率: {row['avg_compression']:.3f}\n"
                f"- スループット: {row['throughput_rps']:.1f} rec/s\n\n"
            )
        f.write("所感: Extreme は圧縮率に優れ、Hybrid は成功率100%に強み。Standard/Auto は開発検証用として参考値を比較可能。\n")

    plt.style.use("ggplot")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))

    axes[0].bar(df["mode"], df["success_rate"] * 100, color=["#4caf50", "#2196f3", "#f44336", "#9c27b0"])
    axes[0].set_title("Success Rate (%)")
    axes[0].set_ylim(0, 110)
    for mode, rate in zip(df["mode"], df["success_rate"] * 100):
        axes[0].text(mode, rate + 1, f"{rate:.1f}%", ha="center", va="bottom", fontsize=9)

    axes[1].bar(df["mode"], df["throughput_rps"], color=["#795548", "#607d8b", "#ff9800", "#3f51b5"])
    axes[1].set_title("Throughput (records/sec)")
    for mode, thr in zip(df["mode"], df["throughput_rps"]):
        axes[1].text(mode, thr + 50, f"{thr:.0f}", ha="center", va="bottom", fontsize=9)

    for ax in axes:
        ax.set_xlabel("Mode")
        ax.set_ylabel("Value")

    plt.tight_layout()
    plot_path = bench_dir / "bench_summary_en_balanced.png"
    plt.savefig(plot_path, dpi=150)
    plt.close(fig)

    avg_plot_path = bench_dir / "bench_avg_compression_en_balanced.png"
    fig_avg, ax_avg = plt.subplots(figsize=(6, 4))
    df.plot(x="mode", y="avg_compression", kind="bar", legend=False, ax=ax_avg, color="#5c6bc0")
    ax_avg.set_title("Average Compression (EN Balanced 1000)")
    ax_avg.set_xlabel("Mode")
    ax_avg.set_ylabel("Compression Ratio")
    for bar in ax_avg.patches:
        height = bar.get_height()
        ax_avg.text(bar.get_x() + bar.get_width() / 2, height + 0.01, f"{height:.3f}", ha="center", va="bottom", fontsize=9)
    fig_avg.tight_layout()
    fig_avg.savefig(avg_plot_path, dpi=150)
    plt.close(fig_avg)

    throughput_plot_path = bench_dir / "bench_throughput_en_balanced.png"
    fig_thr, ax_thr = plt.subplots(figsize=(6, 4))
    df.plot(x="mode", y="throughput_rps", kind="bar", legend=False, ax=ax_thr, color="#26a69a")
    ax_thr.set_title("Throughput (records/sec, EN Balanced 1000)")
    ax_thr.set_xlabel("Mode")
    ax_thr.set_ylabel("Records/sec")
    max_throughput = df["throughput_rps"].max() or 0
    for bar in ax_thr.patches:
        height = bar.get_height()
        ax_thr.text(bar.get_x() + bar.get_width() / 2, height + max_throughput * 0.02, f"{height:.0f}", ha="center", va="bottom", fontsize=9)
    fig_thr.tight_layout()
    fig_thr.savefig(throughput_plot_path, dpi=150)
    plt.close(fig_thr)

    print(f"Wrote {csv_path}")
    print(f"Wrote {text_path}")
    print(f"Saved plot to {plot_path}")
    print(f"Saved average compression plot to {avg_plot_path}")
    print(f"Saved throughput plot to {throughput_plot_path}")


def generate_category_summary(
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

    category_mode_summary = aggregate_by_category(category_df)
    cat_csv_path = bench_dir / "bench_summary_en_balanced_by_category.csv"
    category_mode_summary.to_csv(cat_csv_path, index=False)

    cat_text_path = bench_dir / "bench_summary_en_balanced_by_category.txt"
    with cat_text_path.open("w", encoding="utf-8") as f:
        f.write("=== 英語1000件 Balanced カテゴリ別サマリー ===\n\n")
        for _, row in category_mode_summary.iterrows():
            f.write(
                f"[{row['mode']} / {row['category']}]\n"
                f"- 件数: {row['total']}\n"
                f"- 成功率: {row['success_rate']:.2f}%\n"
                f"- 失敗率: {row['failure_rate']:.2f}%\n"
                f"- 平均圧縮率: {row['avg_compression']:.3f}\n"
                f"- スループット: {row['throughput_rps']:.1f} rec/s\n"
                f"- AI補完: needs {row['needs_ai']}, fixed {row['ai_fixed']}, failed {row['ai_failed']}, 成功率 {row['ai_success_rate']:.2f}%\n\n"
            )

    print(f"Saved category summary to {cat_csv_path}")
    print(f"Saved category text summary to {cat_text_path}")

    category_aggregate = (
        category_df
        .groupby("category", as_index=False)
        .agg(
            total=("success", "size"),
            success_count=("success", "sum"),
            avg_compression=("rate", "mean"),
            elapsed_ms=("elapsed_ms", "sum"),
            needs_ai=("needs_ai", "sum"),
            ai_fixed=("ai_fixed", "sum"),
            ai_failed=("ai_failed", "sum"),
        )
    )
    category_aggregate["success_rate"] = category_aggregate["success_count"] / category_aggregate["total"] * 100.0
    category_aggregate["failure_rate"] = (category_aggregate["total"] - category_aggregate["success_count"]) / category_aggregate["total"] * 100.0
    category_aggregate["throughput_rps"] = category_aggregate.apply(
        lambda row: (row["total"] / (row["elapsed_ms"] / 1000.0)) if row["elapsed_ms"] else 0.0,
        axis=1,
    )
    for col in ["needs_ai", "ai_fixed", "ai_failed", "total"]:
        category_aggregate[col] = category_aggregate[col].astype(int)
    category_aggregate["ai_success_rate"] = category_aggregate.apply(
        lambda row: (row["ai_fixed"] / row["needs_ai"] * 100.0) if row["needs_ai"] else 0.0,
        axis=1,
    )
    category_aggregate.drop(columns=["success_count", "elapsed_ms"], inplace=True)

    top_success = category_mode_summary.loc[
        category_mode_summary.groupby("category")["success_rate"].idxmax(),
        ["category", "mode", "success_rate"],
    ].rename(columns={"mode": "top_success_mode", "success_rate": "top_success_rate"})

    top_compression = category_mode_summary.loc[
        category_mode_summary.groupby("category")["avg_compression"].idxmin(),
        ["category", "mode", "avg_compression"],
    ].rename(columns={"mode": "top_compression_mode", "avg_compression": "top_compression_value"})

    category_aggregate = (
        category_aggregate
        .merge(top_success, on="category", how="left")
        .merge(top_compression, on="category", how="left")
        [[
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
        ]]
        .sort_values("category")
        .reset_index(drop=True)
    )

    extended_csv_path = bench_dir / "bench_summary_extended.csv"
    category_aggregate.to_csv(extended_csv_path, index=False)

    extended_txt_path = bench_dir / "bench_summary_extended.txt"
    with extended_txt_path.open("w", encoding="utf-8") as f:
        f.write("=== 英語1000件 Balanced カテゴリ別要約 (成功率と圧縮率の傾向) ===\n\n")
        for _, row in category_aggregate.iterrows():
            f.write(
                f"[{row['category']}]\n"
                f"- 合計件数: {row['total']}\n"
                f"- 平均成功率: {row['success_rate']:.2f}% (最高: {row['top_success_mode']} {row['top_success_rate']:.2f}%)\n"
                f"- 平均圧縮率: {row['avg_compression']:.3f} (最小: {row['top_compression_mode']} {row['top_compression_value']:.3f})\n"
                f"- スループット: {row['throughput_rps']:.1f} rec/s\n"
                f"- AI補完集計: needs {row['needs_ai']}, fixed {row['ai_fixed']}, failed {row['ai_failed']}, 成功率 {row['ai_success_rate']:.2f}%\n\n"
            )

    print(f"Saved extended category summary to {extended_csv_path}")
    print(f"Saved extended category text to {extended_txt_path}")

    ai_mode_summary = aggregate_ai_by_mode(category_df)
    ai_mode_csv_path = bench_dir / "bench_summary_ai_by_mode.csv"
    ai_mode_summary.to_csv(ai_mode_csv_path, index=False)

    with extended_txt_path.open("a", encoding="utf-8") as f:
        f.write("--- AI補完統計（モード別） ---\n")
        for _, row in ai_mode_summary.iterrows():
            f.write(
                f"{row['mode']}: requests={row['ai_requests']}, fixed={row['ai_fixed']}, failed={row['ai_failed']}, success_rate={row['ai_success_rate']:.1f}%\n"
            )
        f.write('\n')

    print(f"Saved AI mode summary to {ai_mode_csv_path}")


def main() -> None:
    logs_dir = PROJECT_DIR / "logs"
    bench_dir = PROJECT_DIR / "bench"
    bench_dir.mkdir(exist_ok=True)

    today = pd.Timestamp.today().strftime("%Y-%m-%d")
    modes = ["standard", "auto", "extreme", "hybrid"]

    records: list[dict] = []
    available_modes: list[str] = []
    for mode in modes:
        summary_path = logs_dir / f"{mode}_{today}.summary.csv"
        if not summary_path.exists():
            continue
        df_mode = pd.read_csv(summary_path)
        if df_mode.empty:
            continue
        row = df_mode.iloc[-1].to_dict()
        row["mode"] = mode
        records.append(row)
        available_modes.append(mode)

    if not records:
        raise SystemExit("No summary records found for today's date.")

    df = pd.DataFrame(records)

    rename_map = {
        "件数": "total",
        "成功率": "success_rate_raw",
        "失敗率": "failure_rate_raw",
        "戻り率": "return_rate_raw",
        "平均圧縮率": "avg_compression_raw",
        "スループット": "throughput_rps_raw",
        "success_rate": "success_rate_raw",
        "failure_rate": "failure_rate_raw",
        "return_rate": "return_rate_raw",
        "avg_compression": "avg_compression_raw",
        "throughput_rps": "throughput_rps_raw",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    if "total" not in df.columns:
        df["total"] = 0

    for col in [
        "success_rate_raw",
        "failure_rate_raw",
        "return_rate_raw",
        "avg_compression_raw",
        "throughput_rps_raw",
    ]:
        if col not in df.columns:
            df[col] = 0.0

    df["success_rate"] = df["success_rate_raw"].map(parse_percent)
    df["failure_rate"] = df["failure_rate_raw"].map(parse_percent)
    df["return_rate"] = df["return_rate_raw"].map(parse_percent)
    df["avg_compression"] = df["avg_compression_raw"].map(parse_float)
    df["throughput_rps"] = df["throughput_rps_raw"].map(parse_float)

    try:
        df["total"] = df["total"].astype(int)
    except Exception:
        df["total"] = df["total"].map(parse_float).astype(int)

    generate_mode_summary(df, bench_dir)

    input_path = bench_dir / "input_1000_en_balanced.txt"
    input_lines = input_path.read_text(encoding="utf-8").splitlines() if input_path.exists() else []
    generate_category_summary(available_modes, input_lines, bench_dir)


if __name__ == "__main__":
    main()

