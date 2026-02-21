import pandas as pd
from pathlib import Path
from datetime import datetime

def plot_text_bar(freqs, max_width=40):
    """テキストベース棒グラフを返す"""
    if freqs.empty:
        return "(No rule hits to display)"
    max_val = freqs.max()
    bars = []
    for rule, count in freqs.items():
        bar_len = int(count / max_val * max_width)
        bars.append(f"{rule:<35} {'#' * bar_len} ({count})")
    return "\n".join(bars)

if __name__ == "__main__":
    # 最新のレポートディレクトリを特定
    reports_base_dir = Path("bench/reports")
    latest_report_dir = None
    for d in sorted(reports_base_dir.iterdir(), reverse=True):
        if d.is_dir() and d.name.startswith(datetime.now().strftime("%Y-%m-%d")):
            latest_report_dir = d
            break

    if latest_report_dir is None:
        print("[ERROR] 最新のレポートディレクトリが見つかりませんでした。")
    else:
        files = {
            "ai": latest_report_dir / "ai_rule_hits.csv",
            "human": latest_report_dir / "human_rule_hits.csv",
            "common": latest_report_dir / "common_rule_hits.csv"
        }

        for mode, path in files.items():
            print(f"\n===== {mode.upper()} =====")
            if not path.exists():
                print(f"[WARN] {path} が存在しません")
                continue
            
            df = pd.read_csv(path)
            if df.empty:
                print(f"[INFO] {mode.upper()}: No data in {path}")
                continue

            freqs = df["rule"].value_counts().head(15)  # 上位15件
            print(plot_text_bar(freqs))
