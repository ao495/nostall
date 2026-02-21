import pandas as pd
from pathlib import Path
from datetime import datetime

# 対象のCSVファイル一覧
files = {
    "ai": "ai_rule_hits.csv",
    "human": "human_rule_hits.csv",
    "common": "common_rule_hits.csv",
}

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
    for mode, filename in files.items():
        filepath = latest_report_dir / filename
        # if not filepath.exists(): # このチェックを削除
        #     print(f"[WARN] {filepath} が存在しません")
        #     continue

        df = pd.read_csv(filepath)
        counts = df["rule"].value_counts()

        print(f"\n=== {mode.upper()} モード ルール発火ランキング ===")
        print("上位5ルール")
        print(counts.head(5).to_string())

        print("\n下位5ルール")
        print(counts.tail(5).to_string())