# flux_pro/dashboard_cli.py
"""
Flux Pro - Dashboard CLI
グラフ生成とメトリクス集計のダミー版。
Analyzerの出力を読み込み、summary_dashboard.csv と dashboard.png を出力。

Pro ライセンスが有効な場合は、summary_metrics.json と auto_cycle_log.csv から
追加の KPI を集計し、Rich のテーブルで表示する。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
import csv
import json
import os
from pathlib import Path
from typing import Iterable, Optional

import matplotlib.pyplot as plt
import random

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

# ★ Free版では Pro ライセンス機能は不要のため、削除 ★
# from flux_pro.api.stripe_manager import get_subscription_status

BASE_DIR = Path(__file__).resolve().parent
SUMMARY_PATH = BASE_DIR / "summary_metrics.json"
SUMMARY_CSV_PATH = BASE_DIR / "reports" / "summary_metrics.csv"
SUMMARY_PLUS_PATH = BASE_DIR / "reports" / "summary_plus.csv"
AUTO_CYCLE_LOG_PATH = BASE_DIR / "reports" / "auto_cycle_log.csv"

console = Console()


def _as_float_sequence(values: Iterable) -> list[float]:
    """Convert a heterogeneous iterable into a list of floats when possible."""

    floats: list[float] = []
    for value in values:
        if isinstance(value, (int, float)):
            floats.append(float(value))
    return floats


def _extract_numeric(value) -> Optional[float]:
    """Try to coerce nested JSON values (dict/list/scalar) into a representative float."""

    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        floats = _as_float_sequence(value.values())
        if floats:
            return sum(floats) / len(floats)
    if isinstance(value, list):
        floats = _as_float_sequence(value)
        if floats:
            return sum(floats) / len(floats)
    return None


def load_summary_metrics_from_json() -> dict:
    if not SUMMARY_PATH.exists():
        return {}
    try:
        data = json.loads(SUMMARY_PATH.read_text(encoding="utf-8") or "{}")
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def load_summary_metrics_from_csv() -> dict:
    if not SUMMARY_CSV_PATH.exists():
        return {}
    try:
        sums: dict[str, float] = {"compression_ratio": 0.0, "token_savings": 0.0, "avg_time": 0.0}
        counts: dict[str, int] = {"compression_ratio": 0, "token_savings": 0, "avg_time": 0}
        with SUMMARY_CSV_PATH.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                for column in ("compression_ratio", "token_savings", "avg_time"):
                    raw = row.get(column)
                    if raw is None or raw == "":
                        continue
                    try:
                        value = float(raw)
                    except (TypeError, ValueError):
                        continue
                    sums[column] += value
                    counts[column] += 1
        result: dict[str, float] = {}
        for column in ("compression_ratio", "token_savings", "avg_time"):
            if counts[column]:
                result[column] = sums[column] / counts[column]
        return result
    except Exception:
        return {}


def compute_average_compression(summary: dict) -> Optional[float]:
    candidates = [
        summary.get("average_compression_ratio"),
        summary.get("compression_ratio"),
        summary.get("compression_rate"),
        summary.get("compression"),
    ]
    for candidate in candidates:
        value = _extract_numeric(candidate)
        if value is not None:
            return value
    return None


def compute_token_savings(summary: dict) -> Optional[float]:
    candidates = [
        summary.get("token_savings"),
        summary.get("token_savings_pct"),
        summary.get("token_savings_percent"),
        summary.get("tokens_saved"),
    ]
    for candidate in candidates:
        value = _extract_numeric(candidate)
        if value is not None:
            return value
    return None


def compute_average_time(summary: dict) -> Optional[float]:
    candidates = [
        summary.get("avg_time"),
        summary.get("average_elapsed"),
        summary.get("average_time"),
        summary.get("avg_elapsed"),
    ]
    for candidate in candidates:
        value = _extract_numeric(candidate)
        if value is not None:
            return value
    return None


def compute_recovery_success_rate(log_path: Path) -> Optional[float]:
    if not log_path.exists():
        return None
    try:
        with log_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            total = 0
            success = 0
            for row in reader:
                if row.get("action") != "recovery":
                    continue
                total += 1
                if row.get("result") == "success":
                    success += 1
        if total == 0:
            return None
        return success / total
    except Exception:
        return None


def format_percent(value: Optional[float]) -> str:
    if value is None:
        return "—"
    # When already 0-100, avoid double scaling
    scaled = value if value > 1 else value * 100
    return f"{scaled:.1f}%"


def format_seconds(value: Optional[float]) -> str:
    if value is None:
        return "—"
    return f"{value:.2f}s"


def gather_kpi_metrics() -> dict[str, Optional[float]]:
    summary_json = load_summary_metrics_from_json()
    compression_ratio = compute_average_compression(summary_json)
    token_savings = compute_token_savings(summary_json)
    avg_time = compute_average_time(summary_json)

    if any(metric is None for metric in (compression_ratio, token_savings, avg_time)):
        csv_metrics = load_summary_metrics_from_csv()
        if compression_ratio is None:
            compression_ratio = csv_metrics.get("compression_ratio")
        if token_savings is None:
            token_savings = csv_metrics.get("token_savings")
        if avg_time is None:
            avg_time = csv_metrics.get("avg_time")

    return {
        "compression_ratio": compression_ratio,
        "token_savings": token_savings,
        "avg_time": avg_time,
    }


def load_compression_trend(limit: int = 10) -> tuple[int, list[float]]:
    if not SUMMARY_PLUS_PATH.exists():
        return 1, []
    try:
        values: list[float] = []
        with SUMMARY_PLUS_PATH.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                raw = row.get("compression_ratio")
                if raw is None or raw == "":
                    continue
                try:
                    value = float(raw)
                except (TypeError, ValueError):
                    continue
                values.append(value)
        if not values:
            return 1, []
        start_index = max(1, len(values) - min(len(values), limit) + 1)
        sliced = values[-limit:]
        return start_index, sliced
    except Exception:
        return 1, []


def render_pro_panel(kpis: dict[str, Optional[float]], recovery_rate: Optional[float]):
    table = Table(title="Flux Pro KPIs", title_style="bold cyan", show_header=True)
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")

    table.add_row("Avg Compression Ratio", format_percent(kpis.get("compression_ratio")))
    table.add_row("Recovery Success Rate", format_percent(recovery_rate))
    table.add_row("Token Savings", format_percent(kpis.get("token_savings")))
    table.add_row("Avg Time", format_seconds(kpis.get("avg_time")))

    return table


def build_trend_lines(start_index: int, trend: list[float], width: int = 25) -> list[str]:
    if not trend:
        return []

    lines: list[str] = []
    for offset, value in enumerate(trend, start=start_index):
        normalized = value if value <= 1 else value / 100.0
        normalized = max(0.0, min(normalized, 1.0))
        filled = int(round(normalized * width))
        filled = min(filled, width)
        empty = width - filled
        bar_text = "█" * filled + "░" * empty
        index_text = f"{offset:02d}"
        value_text = f"{value:.2f}"
        lines.append(f"{index_text}: {bar_text} {value_text}")
    return lines


def render_compression_trend(start_index: int, trend: list[float]):
    lines = build_trend_lines(start_index, trend)
    if not lines:
        return None

    content = "\n".join(lines)
    return Panel(content, title="Compression Ratio Trend", border_style="cyan")


def fetch_license_status() -> tuple[bool, dict]:
    # ★ Free版では Pro ライセンス機能は不要のため、常にFalseを返す ★
    return False, {"active": False, "note": "Free version - no license check"}


def render_locked_panel(reason: str | None = None) -> Panel:
    message = "Pro features locked\nActive subscription required."
    if reason:
        message += f"\n⚠️ {reason}"
    text = Text(message, style="grey66", justify="center")
    return Panel(text, title="Flux Pro KPIs", border_style="grey27")


def write_markdown_report(
    kpis: dict[str, Optional[float]],
    recovery_rate: Optional[float],
    trend_lines: list[str],
    *,
    is_active: bool,
    license_payload: dict,
) -> None:
    """Generate both the latest and archived Markdown reports."""

    output_dir = Path("output") / "ai_review"
    archive_dir = output_dir / "archive"
    output_dir.mkdir(parents=True, exist_ok=True)
    archive_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    report_path = output_dir / "pro_dashboard_summary.md"
    archive_path = archive_dir / f"{timestamp}.md"

    lines = [
        "# Flux Pro Dashboard Summary",
        f"Generated at (UTC): {timestamp}",
        "",
        "## 1. Key Performance Indicators",
        f"- Avg Compression Ratio: {format_percent(kpis.get('compression_ratio'))}",
        f"- Recovery Success Rate: {format_percent(recovery_rate)}",
        f"- Token Savings: {format_percent(kpis.get('token_savings'))}",
        f"- Avg Time: {format_seconds(kpis.get('avg_time'))}",
        "",
        "## 2. Compression Ratio Trend",
        "```",
        *trend_lines,
        "```",
        "",
        "## 3. License Status",
        f"{'Active' if is_active else 'Inactive'} (status: {license_payload.get('status', 'unknown')})",
    ]

    text = "\n".join(lines) + "\n"
    report_path.write_text(text, encoding="utf-8")
    archive_path.write_text(text, encoding="utf-8")

    print(f"[Dashboard] Markdown reports written:")
    print(f"  - Latest : {report_path}")
    print(f"  - Archive: {archive_path}")


def _parse_kpi_from_text(text: str, pattern: str) -> Optional[float]:
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return None
    try:
        return float(match.group(1))
    except (TypeError, ValueError):
        return None


def _parse_archive_date(path: Path) -> Optional[datetime]:
    name = path.stem  # without extension
    # Preferred pattern: pro_dashboard_summary_YYYYMMDD
    match = re.match(r"pro_dashboard_summary_(\d{8})", name)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y%m%d")
        except ValueError:
            return None
    # Fallback to legacy timestamp: YYYYMMDDTHHMMSS
    match = re.match(r"(\d{8})T\d{6}$", name)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y%m%d")
        except ValueError:
            return None
    return None


def generate_weekly_report(*, auto: bool = False, output_dir: Path | str | None = None) -> None:
    archive_dir = Path("output") / "ai_review" / "archive"
    if not archive_dir.exists():
        return

    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=6)

    files: list[tuple[datetime, Path]] = []
    for file_path in archive_dir.glob("*.md"):
        file_date = _parse_archive_date(file_path)
        if file_date is None:
            continue
        file_date = file_date.date()
        if start_date <= file_date <= today:
            files.append((datetime.combine(file_date, datetime.min.time(), tzinfo=timezone.utc), file_path))

    if not files:
        return

    files.sort()

    kpi_values = {
        "compression": [],
        "recovery": [],
        "savings": [],
        "avg_time": [],
    }

    percent_pattern = r":\s*([0-9]+(?:\.[0-9]+)?)%"
    time_pattern = r"Avg Time:\s*([0-9]+(?:\.[0-9]+)?)\s*s"

    for _, path in files:
        text = path.read_text(encoding="utf-8")
        compression = _parse_kpi_from_text(text, rf"Avg Compression Ratio{percent_pattern}")
        recovery = _parse_kpi_from_text(text, rf"Recovery Success Rate{percent_pattern}")
        savings = _parse_kpi_from_text(text, rf"Token Savings{percent_pattern}")
        avg_time = _parse_kpi_from_text(text, time_pattern)

        if compression is not None:
            kpi_values["compression"].append(compression)
        if recovery is not None:
            kpi_values["recovery"].append(recovery)
        if savings is not None:
            kpi_values["savings"].append(savings)
        if avg_time is not None:
            kpi_values["avg_time"].append(avg_time)

    def _average(values: list[float]) -> Optional[float]:
        return sum(values) / len(values) if values else None

    avg_compression = _average(kpi_values["compression"])
    avg_recovery = _average(kpi_values["recovery"])
    avg_savings = _average(kpi_values["savings"])
    avg_time_val = _average(kpi_values["avg_time"])

    report_lines = [
        "Flux Pro Weekly Report",
        f"Period: {start_date.isoformat()} ～ {today.isoformat()}",
        "",
        f"Avg Compression Ratio: {format_percent(avg_compression)}",
        "",
        f"Recovery Success Rate: {format_percent(avg_recovery)}",
        "",
        f"Token Savings: {format_percent(avg_savings)}",
        "",
        f"Avg Time: {format_seconds(avg_time_val)}",
        "",
        "```markdown",
        "コードをコピーする",
        "```",
    ]

    report_text = "\n".join(report_lines) + "\n"

    weekly_path = Path("output") / "ai_review" / "weekly_report.md"
    weekly_path.write_text(report_text, encoding="utf-8")
    print(f"[Weekly Report] Generated: {weekly_path}")

    if output_dir:
        target_dir = Path(output_dir)
        target_dir.mkdir(parents=True, exist_ok=True)
        target_md = target_dir / "weekly_report.md"
        target_md.write_text(report_text, encoding="utf-8")

        # Generate a simple bar chart summarising KPI averages
        metrics = {
            "Compression": avg_compression or 0.0,
            "Recovery": avg_recovery or 0.0,
            "Savings": avg_savings or 0.0,
        }
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.bar(metrics.keys(), metrics.values(), color=["#1f77b4", "#2ca02c", "#ff7f0e"])
        ax.set_ylabel("Percentage")
        ax.set_ylim(0, 100)
        ax.set_title("Flux Weekly KPI Summary")
        for idx, value in enumerate(metrics.values()):
            ax.text(idx, value + 1, f"{value:.1f}%", ha="center", va="bottom")
        png_path = target_dir / "weekly_summary.png"
        fig.tight_layout()
        fig.savefig(png_path)
        plt.close(fig)
        if not auto:
            print(f"[Weekly Report] Assets copied to: {target_dir}")

def main():
    is_active, status_payload = fetch_license_status()
    kpis = gather_kpi_metrics()
    recovery_rate = compute_recovery_success_rate(AUTO_CYCLE_LOG_PATH)
    start_index, trend = load_compression_trend()
    trend_lines = build_trend_lines(start_index, trend) if is_active else []

    if is_active:
        console.print(render_pro_panel(kpis, recovery_rate))
        trend_renderable = render_compression_trend(start_index, trend)
        if trend_renderable is not None:
            console.print(trend_renderable)
    else:
        reason = status_payload.get("error") if isinstance(status_payload, dict) else None
        console.print(render_locked_panel(reason))

    print("[Dashboard] Generating metrics and charts...")

    out_dir = Path("output/ai_review")
    out_dir.mkdir(parents=True, exist_ok=True)

    # ダミーデータ生成
    metrics = [
        ("compression_rate", round(random.uniform(0.4, 0.6), 3)),
        ("recovery_rate", round(random.uniform(0.95, 1.0), 3)),
        ("throughput", round(random.uniform(0.8, 1.2), 3))
    ]

    # CSV出力
    csv_path = out_dir / "summary_dashboard.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["metric", "value"])
        writer.writerows(metrics)

    # グラフ出力
    png_path = out_dir / "dashboard.png"
    plt.bar([m[0] for m in metrics], [m[1] for m in metrics])
    plt.title("Flux Dashboard Metrics")
    plt.savefig(png_path)
    plt.close()

    print(f"[Dashboard] Dashboard generated: {csv_path} / {png_path}")
    print("[Dashboard] Done at", datetime.utcnow().isoformat())

    license_payload = status_payload if isinstance(status_payload, dict) else {}
    write_markdown_report(
        kpis,
        recovery_rate,
        trend_lines,
        is_active=is_active,
        license_payload=license_payload,
    )
    generate_weekly_report()

# ============================================================
# Simple dashboard generator for Free version
# ============================================================

def generate_dashboard(project_root=None, output_path=None):
    """
    Free版ダッシュボード生成
    summary_metrics.json を読み取って dashboard.png を出力する簡易実装
    """
    import json
    import matplotlib.pyplot as plt
    from pathlib import Path

    if output_path is None:
        output_path = Path(project_root) / "dashboard.png"

    summary_file = Path(project_root) / "summary_metrics.json"

    if not summary_file.exists():
        # ない場合はダミー出力
        plt.figure(figsize=(6, 4))
        plt.text(0.5, 0.5, "No summary_metrics.json found", ha='center')
        plt.title("Dashboard (Free)")
        plt.savefig(output_path)
        plt.close()
        return str(output_path)

    with open(summary_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # データのシンプル可視化
    keys = list(data.keys())
    values = [data[k] if isinstance(data[k], (int, float)) else 0 for k in keys]

    plt.figure(figsize=(8, 5))
    plt.bar(keys, values)
    plt.title("NoStall Dashboard (Free)")
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()

    return str(output_path)

if __name__ == "__main__":
    main()
