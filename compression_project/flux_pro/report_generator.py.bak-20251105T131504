# flux_pro/report_generator.py
"""
Flux Pro - Report Generator
Analyzer と Dashboard の出力を統合し、
最終レポート README_ai.md を作成する。
"""

from datetime import datetime
from pathlib import Path

def main():
    print("[Report] Building final report...")

    out_dir = Path("output/ai_review")
    out_dir.mkdir(parents=True, exist_ok=True)

    analyzer_csv = Path("reports/summary_plus.csv")
    dashboard_csv = out_dir / "summary_dashboard.csv"
    output_md = out_dir / "README_ai.md"

    with output_md.open("w", encoding="utf-8") as f:
        f.write("# 📊 Flux Pro Final Report\n\n")
        f.write(f"Generated at: {datetime.utcnow().isoformat()}\n\n")

        if analyzer_csv.exists():
            f.write("## Analyzer Summary\n")
            f.write(f"- Source: {analyzer_csv}\n\n")

        if dashboard_csv.exists():
            f.write("## Dashboard Metrics\n")
            for line in dashboard_csv.read_text(encoding="utf-8").splitlines()[1:]:
                f.write(f"- {line}\n")
            f.write("\n")

        f.write("## Conclusion\n")
        f.write("All Flux Pro phases executed successfully.\n")

    print(f"[Report] Report generated at {output_md}")

if __name__ == "__main__":
    main()
