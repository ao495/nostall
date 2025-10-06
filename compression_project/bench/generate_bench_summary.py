import pandas as pd
from pathlib import Path
import argparse
from datetime import datetime

def generate_summary(reports_dir: Path):
    all_summaries = []
    
    # reports_dir 内のすべての *.summary.csv ファイルを検索
    for summary_file in reports_dir.glob("*summary.csv"):
        try:
            df = pd.read_csv(summary_file)
            # summary.csv は通常1行なので、最初の行を読み込む
            if not df.empty:
                # ファイル名からモードを抽出 (例: standard_YYYY-MM-DD.summary.csv -> standard)
                mode = summary_file.name.split('_')[0]
                df['mode'] = mode

                # パーセンテージ表記のカラムを数値に変換
                for col in ['success_rate', 'failure_rate', 'return_rate', 'recovery_success_rate', 'min_rule_hit_rate']:
                    if col in df.columns:
                        df[col] = df[col].astype(str).str.rstrip('%').astype(float)

                all_summaries.append(df)
        except Exception as e:
            print(f"Error reading summary file {summary_file}: {e}")

    if not all_summaries:
        print(f"No summary CSV files found in {reports_dir}")
        return

    combined_df = pd.concat(all_summaries, ignore_index=True)

    # 日次サマリーの計算
    # 各モードの平均値などを計算する
    daily_summary = combined_df.groupby('mode').agg({
        'total': 'sum',
        'success_rate': 'mean',
        'failure_rate': 'mean',
        'return_rate': 'mean',
        'avg_compression': 'mean',
        'throughput_rps': 'mean',
        'recovery_attempts': 'sum',
        'recovery_successes': 'sum',
        'recovery_success_rate': 'mean',
        'min_rule_hits': 'sum',
        'min_rule_hit_rate': 'mean'
    }).reset_index()

    # 日付をファイル名に含める
    today_str = reports_dir.name # reports_dir は bench/reports/YYYY-MM-DD なので、ディレクトリ名が日付
    output_file = reports_dir.parent / f"daily_summary_{today_str}.csv"
    daily_summary.to_csv(output_file, index=False)
    print(f"Daily summary generated at {output_file}")

def main():
    parser = argparse.ArgumentParser(description="Generate daily benchmark summary from mode-specific summary CSVs.")
    parser.add_argument("--reports-dir", type=Path, required=True, help="The directory containing mode-specific summary CSVs (e.g., bench/reports/YYYY-MM-DD).")
    args = parser.parse_args()

    generate_summary(args.reports_dir)

if __name__ == "__main__":
    main()