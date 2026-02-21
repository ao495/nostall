
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, Iterable

import pandas as pd

# This module generates analytics and visual reports for compression runs.

try:  # Optional dependency for plotting
    import matplotlib.pyplot as plt  # type: ignore
except ImportError:  # pragma: no cover - matplotlib may be absent
    plt = None


def get_latest_log_dir(base_dir: str = "logs") -> Path:
    base_path = Path(base_dir)
    if not base_path.exists():
        raise FileNotFoundError(f"Log base directory does not exist: {base_dir}")

    candidate_dirs = [d for d in base_path.iterdir() if d.is_dir()]
    if not candidate_dirs:
        raise FileNotFoundError("No run directories were found.")

    latest_dir = max(candidate_dirs, key=lambda d: d.stat().st_mtime)
    print(f"[INFO] Latest log directory: {latest_dir}")
    return latest_dir


def _read_reduction_series(path: Path) -> pd.Series | None:
    if not path.exists():
        return None

    try:
        df = pd.read_csv(path)
    except Exception as exc:  # pragma: no cover - defensive
        print(f"[WARN] Failed to read {path.name}: {exc}")
        return None

    case_col = next((col for col in ("case_no", "id", "case") if col in df.columns), None)
    if case_col is None:
        print(f"[WARN] {path.name} is missing a case identifier column.")
        return None

    reduction_col = next(
        (
            col
            for col in ("reduction", "reduction_percent", "reduction_percentage", "reduction_value")
            if col in df.columns
        ),
        None,
    )
    if reduction_col is None:
        print(f"[WARN] {path.name} is missing a reduction column.")
        return None

    df[case_col] = pd.to_numeric(df[case_col], errors="coerce")
    reduction_series = df[reduction_col].astype(str).str.replace("%", "", regex=False)
    df["reduction_value"] = pd.to_numeric(reduction_series, errors="coerce")
    cleaned = df.dropna(subset=[case_col, "reduction_value"])
    if cleaned.empty:
        print(f"[WARN] {path.name} did not contain usable reduction values.")
        return None

    return cleaned.groupby(case_col)["reduction_value"].mean()


def load_reduction_map(log_dir: Path) -> pd.Series | None:
    """Return mapping case_no -> reduction percentage, preferring reduction_log.csv."""

    sources = [log_dir / "reduction_log.csv", log_dir / "compression_log.csv"]
    merged: pd.Series | None = None
    for source in sources:
        series = _read_reduction_series(source)
        if series is None:
            continue
        merged = series if merged is None else series.combine_first(merged)

    if merged is None:
        print("[WARN] No reduction data could be loaded.")
        return None

    return merged


def analyze_rule_hits(
    log_dir: Path,
    top_n: int = 10,
    bar_scale: int = 3,
    reduction_map: pd.Series | None = None,
) -> None:
    for filename, label in (
        ("ai_rule_hits.csv", "AI"),
        ("human_rule_hits.csv", "HUMAN"),
        ("common_rule_hits.csv", "COMMON"),
    ):
        path = log_dir / filename
        if not path.exists():
            print(f"[WARN] Missing rule-hit file: {path}")
            continue

        df = pd.read_csv(path)
        if df.empty:
            print(f"[INFO] {label}: file contains no data ({filename})")
            continue
        if "rule" not in df.columns:
            print(f"[WARN] {filename} is missing the 'rule' column. Skipping.")
            continue
        if "id" not in df.columns:
            print(f"[WARN] {filename} is missing the 'id' column. Skipping.")
            continue

        print()
        print(f"===== {label} MODE =====")
        counts = df["rule"].value_counts().head(top_n)
        for rule, count in counts.items():
            bar = "#" * max(1, int(count * bar_scale))
            print(f"{rule:40s} {bar} ({count})")

        if reduction_map is None:
            continue

        merged = df.merge(
            reduction_map.rename("reduction"),
            left_on="id",
            right_index=True,
            how="left",
        )
        rule_reduction = (
            merged.dropna(subset=["reduction"])
            .groupby("rule")["reduction"]
            .mean()
            .sort_values(ascending=False)
            .head(top_n)
        )
        if not rule_reduction.empty:
            print("\n--- AVG REDUCTION ---")
            for rule, value in rule_reduction.items():
                print(f"{rule:40s} {value:6.2f}%")

        impact_ready = merged.dropna(subset=["reduction"])
        if impact_ready.empty:
            continue

        impact_table = (
            impact_ready.groupby("rule")
            .agg(hits=("rule", "size"), avg_reduction=("reduction", "mean"))
        )
        impact_table["impact_score"] = impact_table["hits"] * impact_table["avg_reduction"]
        impact_top = impact_table.sort_values("impact_score", ascending=False).head(top_n)
        if impact_top.empty:
            continue

        print("\n--- HITS x REDUCTION SCORE ---")
        for rule, row in impact_top.iterrows():
            hits = int(row["hits"])
            avg = row["avg_reduction"]
            score = row["impact_score"]
            print(f"{rule:40s} hits={hits:4d}  avg={avg:6.2f}%  score={score:7.2f}")


def _compute_rule_metrics(rule_df: pd.DataFrame, reduction_map: pd.Series | None) -> pd.DataFrame:
    metrics = rule_df["rule"].value_counts().rename_axis("rule").reset_index(name="hits")

    if reduction_map is None or "id" not in rule_df.columns:
        metrics["avg_reduction"] = pd.NA
    else:
        merged = rule_df.merge(
            reduction_map.rename("reduction"),
            left_on="id",
            right_index=True,
            how="left",
        )
        reductions = (
            merged.dropna(subset=["reduction"])
            .groupby("rule")["reduction"]
            .mean()
        )
        metrics = metrics.merge(
            reductions.rename("avg_reduction"),
            on="rule",
            how="left",
        )

    metrics["impact_score"] = metrics["hits"] * metrics["avg_reduction"].fillna(0)
    return metrics


def build_mode_tables(
    log_dir: Path,
    reduction_map: pd.Series | None,
    modes: Iterable[str],
) -> Dict[str, pd.DataFrame]:
    tables: Dict[str, pd.DataFrame] = {}
    for mode in modes:
        rule_path = log_dir / f"{mode}_rule_hits.csv"
        if not rule_path.exists():
            print(f"[WARN] Missing {mode}_rule_hits.csv; skipping {mode} mode.")
            continue

        df = pd.read_csv(rule_path)
        if df.empty or "rule" not in df.columns:
            print(f"[WARN] {mode}_rule_hits.csv has no usable data. Skipping {mode} mode.")
            continue

        metrics = _compute_rule_metrics(df, reduction_map)
        if metrics.empty:
            continue

        tables[mode] = metrics.rename(
            columns={
                "hits": f"{mode}_hits",
                "avg_reduction": f"{mode}_avg_reduction",
                "impact_score": f"{mode}_impact",
            }
        )

    return tables


def export_core_rules(
    merged: pd.DataFrame,
    export_path: Path,
    top_n: int,
) -> None:
    export_path.parent.mkdir(parents=True, exist_ok=True)
    merged.head(top_n).to_csv(export_path, index=False)
    print(f"[INFO] Core rule list exported to {export_path}")


def export_rare_rules(
    mode_tables: Dict[str, pd.DataFrame],
    export_path: Path,
    hits_threshold: int,
    avg_threshold: float,
) -> None:
    rows = []
    for mode, table in mode_tables.items():
        hits_col = f"{mode}_hits"
        avg_col = f"{mode}_avg_reduction"
        impact_col = f"{mode}_impact"
        filtered = table[
            (table[hits_col] <= hits_threshold)
            & (table[avg_col].notna())
            & (table[avg_col] >= avg_threshold)
        ].copy()
        if filtered.empty:
            continue
        filtered["mode"] = mode
        filtered.rename(
            columns={
                hits_col: "hits",
                avg_col: "avg_reduction",
                impact_col: "impact_score",
            },
            inplace=True,
        )
        rows.append(filtered[["mode", "rule", "hits", "avg_reduction", "impact_score"]])

    if not rows:
        print("[INFO] No rare-but-strong rules matched the thresholds.")
        return

    output = pd.concat(rows, ignore_index=True)
    output_path = Path(export_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output.sort_values(["avg_reduction", "hits"], ascending=[False, True]).to_csv(output_path, index=False)
    print(f"[INFO] Rare strong rules exported to {output_path}")


def compare_cross_modes(
    log_dir: Path,
    reduction_map: pd.Series | None,
    modes: Iterable[str] = ("ai", "human", "common"),
    top_n: int = 10,
    export_path: Path | None = None,
    mode_tables: Dict[str, pd.DataFrame] | None = None,
) -> pd.DataFrame | None:
    """Compare shared rules across multiple modes."""

    if mode_tables is None:
        mode_tables = build_mode_tables(log_dir, reduction_map, modes)

    if len(mode_tables) < 2:
        print("[INFO] Not enough modes with data to perform cross-mode comparison.")
        return None

    merged: pd.DataFrame | None = None
    for mode in modes:
        table = mode_tables.get(mode)
        if table is None:
            continue
        merged = table if merged is None else merged.merge(table, on="rule", how="inner")

    if merged is None or merged.empty:
        print("[INFO] No common rules found across the selected modes.")
        return None

    impact_cols = [col for col in merged.columns if col.endswith("_impact")]
    merged["avg_impact"] = merged[impact_cols].mean(axis=1)
    merged = merged.sort_values("avg_impact", ascending=False)

    display_df = merged.head(top_n)

    print("\n================= CROSS-MODE RULE COMPARISON =================")
    header = "Rule".ljust(40)
    for mode in modes:
        if f"{mode}_hits" in display_df.columns:
            header += f"{mode.upper()}(hits,avg,impact)".ljust(32)
    print(header)
    print("-" * len(header))

    for _, row in display_df.iterrows():
        line = f"{row['rule'][:38].ljust(40)}"
        for mode in modes:
            hits_col = f"{mode}_hits"
            avg_col = f"{mode}_avg_reduction"
            impact_col = f"{mode}_impact"
            if hits_col not in row:
                continue
            hits_val = int(row[hits_col])
            avg_val = row[avg_col]
            impact_val = row[impact_col]
            if pd.isna(avg_val):
                line += f"{hits_val}, ---, --".ljust(32)
            else:
                line += f"{hits_val},{avg_val:6.2f}%,{impact_val:7.2f}".ljust(32)
        print(line)

    print("-" * len(header))
    top = display_df.iloc[0]
    print(f" Strongest overall impact: {top['rule']} ({top['avg_impact']:.2f})")

    if export_path:
        export_core_rules(merged, export_path, top_n)

    return merged


def load_run_metrics(
    logs_root: Path,
    run_tag: str,
    modes: Iterable[str],
) -> pd.DataFrame:
    log_dir = logs_root / run_tag
    if not log_dir.exists():
        raise FileNotFoundError(f"Run directory not found: {log_dir}")

    reduction_map = load_reduction_map(log_dir)
    mode_tables = build_mode_tables(log_dir, reduction_map, modes)
    if not mode_tables:
        raise ValueError(f"No usable rule data found for run {run_tag}")

    rows = []
    for mode, table in mode_tables.items():
        hits_col = f"{mode}_hits"
        avg_col = f"{mode}_avg_reduction"
        impact_col = f"{mode}_impact"
        subset = table[["rule", hits_col, avg_col, impact_col]].copy()
        subset.rename(
            columns={
                hits_col: "hits",
                avg_col: "avg_reduction",
                impact_col: "impact",
            },
            inplace=True,
        )
        subset["mode"] = mode
        rows.append(subset)

    combined = pd.concat(rows, ignore_index=True)

    combined["weighted_reduction"] = (
        combined["avg_reduction"].fillna(0) * combined["hits"].fillna(0)
    )

    aggregated = combined.groupby("rule", as_index=False).agg(
        hits=("hits", "sum"),
        impact=("impact", "sum"),
        weighted_reduction=("weighted_reduction", "sum"),
    )

    aggregated["avg_reduction"] = aggregated.apply(
        lambda row: (row["weighted_reduction"] / row["hits"]) if row["hits"] else 0.0,
        axis=1,
    )
    aggregated.drop(columns=["weighted_reduction"], inplace=True)
    aggregated["run_tag"] = run_tag

    return aggregated


def compare_runs(
    logs_root: Path,
    run_a: str,
    run_b: str,
    modes: Iterable[str],
    export_path: Path | None = None,
) -> pd.DataFrame:
    df_a = load_run_metrics(logs_root, run_a, modes)
    df_b = load_run_metrics(logs_root, run_b, modes)

    merged = df_a.merge(
        df_b,
        on="rule",
        how="outer",
        suffixes=("_A", "_B"),
    )

    for col in ["hits_A", "hits_B", "impact_A", "impact_B", "avg_reduction_A", "avg_reduction_B"]:
        if col not in merged.columns:
            merged[col] = 0.0
        merged[col] = merged[col].fillna(0)

    merged["ΔHits"] = merged["hits_B"] - merged["hits_A"]
    merged["ΔImpact"] = merged["impact_B"] - merged["impact_A"]
    merged["ΔReduction"] = merged["avg_reduction_B"] - merged["avg_reduction_A"]

    merged = merged.sort_values("ΔImpact", ascending=False)

    print(f"\n===== COMPARISON: {run_a} → {run_b} =====")
    display_cols = [
        "rule",
        "hits_A",
        "hits_B",
        "ΔHits",
        "impact_A",
        "impact_B",
        "ΔImpact",
        "ΔReduction",
    ]
    print(merged[display_cols].to_string(index=False))

    if export_path:
        export_path.parent.mkdir(parents=True, exist_ok=True)
        merged.to_csv(export_path, index=False)
        print(f"\n✅ Comparison exported to {export_path}")

    return merged


def _plot_delta_impact(df: pd.DataFrame, charts_dir: Path, run_a: str, run_b: str) -> Path | None:
    if plt is None:
        return None

    df_sorted = df.sort_values("ΔImpact", ascending=False).head(15)
    if df_sorted.empty:
        return None

    charts_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(df_sorted["rule"], df_sorted["ΔImpact"], color="steelblue")
    ax.invert_yaxis()
    ax.set_xlabel("ΔImpact")
    ax.set_title(f"Top ΔImpact Rules ({run_a} → {run_b})")
    plt.tight_layout()

    img_path = charts_dir / "delta_impact_top15.png"
    fig.savefig(img_path, dpi=150)
    plt.close(fig)
    return img_path


def _plot_delta_reduction(df: pd.DataFrame, charts_dir: Path, run_a: str, run_b: str) -> Path | None:
    if plt is None:
        return None

    df_sorted = df.sort_values("ΔReduction", ascending=False).head(15)
    if df_sorted.empty:
        return None

    charts_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(df_sorted["rule"], df_sorted["ΔReduction"], color="salmon")
    ax.invert_yaxis()
    ax.set_xlabel("ΔReduction")
    ax.set_title(f"Top ΔReduction Rules ({run_a} → {run_b})")
    plt.tight_layout()

    img_path = charts_dir / "delta_reduction_top15.png"
    fig.savefig(img_path, dpi=150)
    plt.close(fig)
    return img_path


def export_comparison_report(
    df: pd.DataFrame,
    run_a: str,
    run_b: str,
    logs_root: Path,
    export_md: bool,
    export_pdf: bool,
) -> None:
    reports_root = Path("outputs") / "reports" / run_b
    reports_root.mkdir(parents=True, exist_ok=True)
    charts_dir = reports_root / "charts"

    chart_paths: list[Path] = []
    if (export_md or export_pdf) and plt is not None:
        impact_chart = _plot_delta_impact(df, charts_dir, run_a, run_b)
        reduction_chart = _plot_delta_reduction(df, charts_dir, run_a, run_b)
        chart_paths = [p for p in [impact_chart, reduction_chart] if p is not None]
    elif (export_md or export_pdf) and plt is None:
        print("[WARN] matplotlib is not available; skipping chart generation.")

    df_sorted = df.sort_values("ΔImpact", ascending=False)
    top_positive = df_sorted.head(5)
    top_negative = df_sorted.tail(5)

    summary = [
        f"# Comparison Report: {run_a} → {run_b}",
        "",
        "| Metric | Run A | Run B | Δ Change |",
        "|--------|--------|--------|----------|",
        f"| Total Rules | {len(df)} | {len(df)} | 0 |",
        f"| Avg ΔImpact | {df['ΔImpact'].mean():+.4f} | – | – |",
        f"| Avg ΔReduction | {df['ΔReduction'].mean():+.4f} | – | – |",
        "",
        "---",
        "",
        "## Top 5 Positive Impact Rules",
    ]

    try:
        summary.append(top_positive[["rule", "ΔImpact", "ΔReduction"]].to_markdown(index=False))
    except Exception:
        summary.extend(top_positive[["rule", "ΔImpact", "ΔReduction"]].to_string(index=False).splitlines())

    summary.extend(["", "## Top 5 Negative Impact Rules"])

    try:
        summary.append(top_negative[["rule", "ΔImpact", "ΔReduction"]].to_markdown(index=False))
    except Exception:
        summary.extend(top_negative[["rule", "ΔImpact", "ΔReduction"]].to_string(index=False).splitlines())

    summary.extend([
        "",
        "---",
        "Generated automatically by `analyze_rule_hits.py`",
    ])

    if export_md and chart_paths:
        summary.extend([
            "",
            "## Charts",
        ])
        for chart in chart_paths:
            try:
                rel = chart.relative_to(reports_root)
            except ValueError:
                rel = chart.name
            summary.append(f"![{chart.stem}]({rel})")

    summary_text = "\n".join(summary)

    if export_md:
        md_path = reports_root / "comparison_report.md"
        md_path.write_text(summary_text, encoding="utf-8")
        print(f"✅ Markdown report saved → {md_path}")

    if export_pdf:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer
        except ImportError as exc:
            print(f"[WARN] Unable to export PDF (reportlab missing): {exc}")
            return

        pdf_path = reports_root / "comparison_report.pdf"
        styles = getSampleStyleSheet()
        story = []
        for line in summary_text.split("\n"):
            if not line.strip():
                story.append(Spacer(1, 6))
            else:
                story.append(Paragraph(line, styles["Normal"]))

        for chart in chart_paths:
            story.append(Spacer(1, 12))
            story.append(Image(str(chart), width=400, height=250))

        pdf_doc = SimpleDocTemplate(str(pdf_path), pagesize=A4)
        pdf_doc.build(story)
        print(f"✅ PDF report saved → {pdf_path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze rule hits and cross-mode impact.")
    parser.add_argument("--logs-root", default="logs", help="Base directory containing run folders")
    parser.add_argument("--run-tag", help="Optional run folder to analyze")
    parser.add_argument("--modes", nargs="+", default=["ai", "human", "common"], help="Modes to include")
    parser.add_argument("--top-rules", type=int, default=10, help="Number of top rules to display/export")
    parser.add_argument(
        "--export-core",
        help="Path to export top impact rules CSV (also used for --compare output)",
    )
    parser.add_argument("--export-rare", help="Path to export rare-but-strong rules CSV")
    parser.add_argument("--rare-hits-threshold", type=int, default=5, help="Maximum hits to qualify as rare")
    parser.add_argument("--rare-avg-threshold", type=float, default=15.0, help="Minimum avg reduction to qualify as strong")
    parser.add_argument(
        "--compare",
        nargs=2,
        metavar=("RUN_A", "RUN_B"),
        help="Compare two runs: e.g. --compare run_20251010a recheck_20251010b",
    )
    parser.add_argument(
        "--export-md",
        action="store_true",
        help="Export Markdown report for comparisons to logs/<runB>/reports/",
    )
    parser.add_argument(
        "--export-pdf",
        action="store_true",
        help="Export PDF report for comparisons (requires reportlab)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    try:
        logs_root = Path(args.logs_root)

        if args.compare:
            run_a, run_b = args.compare
            comparison_df = compare_runs(
                logs_root,
                run_a,
                run_b,
                args.modes,
                export_path=Path(args.export_core) if args.export_core else None,
            )
            if comparison_df is not None and (args.export_md or args.export_pdf):
                export_comparison_report(
                    comparison_df,
                    run_a,
                    run_b,
                    logs_root,
                    export_md=args.export_md,
                    export_pdf=args.export_pdf,
                )
            sys.exit(0)

        if args.run_tag:
            target_dir = logs_root / args.run_tag
        else:
            target_dir = get_latest_log_dir(logs_root)

        reduction_map = load_reduction_map(target_dir)

        analyze_rule_hits(
            target_dir,
            top_n=args.top_rules,
            reduction_map=reduction_map,
        )

        mode_tables = build_mode_tables(target_dir, reduction_map, args.modes)
        merged = compare_cross_modes(
            target_dir,
            reduction_map=reduction_map,
            modes=args.modes,
            top_n=args.top_rules,
            export_path=Path(args.export_core) if args.export_core else None,
            mode_tables=mode_tables,
        )

        if args.export_rare:
            export_rare_rules(
                mode_tables,
                export_path=Path(args.export_rare),
                hits_threshold=args.rare_hits_threshold,
                avg_threshold=args.rare_avg_threshold,
            )

    except Exception as exc:
        print(f"[ERROR] {exc}")
