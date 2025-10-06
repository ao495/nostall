import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
import os
import re
import argparse
from datetime import datetime, timedelta
from typing import List

def generate_plots_and_report(log_files: List[Path], output_dir: Path, report_date_str: str):
    # 出力ディレクトリの作成
    output_dir.mkdir(parents=True, exist_ok=True)
    plots_dir = output_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    # 全てのログファイルを結合してDataFrameを作成
    all_df = pd.DataFrame()
    recovery_data = []

    for log_file in log_files:
        try:
            df = pd.read_csv(log_file)
            # ファイル名からモードと日付を抽出
            match = re.match(r'(.+)_(\d{4}-\d{2}-\d{2})\.summary\.csv', log_file.name)
            if match:
                mode_from_filename = match.group(1)
                log_date = match.group(2)
                df['mode'] = mode_from_filename
                df['date'] = log_date # 日付カラムを追加

                # 成功率を数値に変換
                if 'success_rate' in df.columns:
                    df['success_rate'] = df['success_rate'].str.rstrip('%').astype(float)
                
                # 日本語カラム名を英語に変換
                if '平均圧縮率' in df.columns:
                    df['avg_compression'] = df['平均圧縮率'].astype(float)
                if 'スループット' in df.columns:
                    df['throughput_rps'] = df['スループット'].astype(float)

                all_df = pd.concat([all_df, df], ignore_index=True)

                # リカバリーデータもここで収集
                if 'recovery_attempts' in df.columns and 'recovery_successes' in df.columns:
                    row = df.iloc[0] # summary.csvは通常1行なので
                    recovery_attempts = row['recovery_attempts']
                    recovery_successes = row['recovery_successes']
                    
                    recovery_success_rate = (recovery_successes / recovery_attempts * 100) if recovery_attempts > 0 else 0
                    recovery_data.append({'date': log_date, 'recovery_success_rate': recovery_success_rate})

        except Exception as e:
            print(f"Error reading log file {log_file}: {e}")

    if all_df.empty:
        print("No data found for the specified date(s).")
        return

    # モードごとの集計 (各モードの最新日付のデータを使用するか、平均を取るか)
    # 今回は、指定された日付範囲内の全データの平均を取る
    grouped_df = all_df.groupby('mode').agg({
        'total': 'sum',
        'success_rate': 'mean',
        'avg_compression': 'mean',
        'throughput_rps': 'mean'
    }).reset_index()

    # グラフ生成関数
    def create_bar_chart(data, x_col, y_col, title, ylabel, filename):
        plt.figure(figsize=(10, 6))
        plt.bar(data[x_col], data[y_col], color='skyblue')
        plt.title(title)
        plt.xlabel(x_col.replace('_', ' ').title())
        plt.ylabel(ylabel)
        plt.xticks(rotation=45, ha='right')
        plt.tight_layout()
        plt.savefig(plots_dir / filename, dpi=150)
        plt.close()

    # 成功率のグラフ
    if 'success_rate' in grouped_df.columns:
        create_bar_chart(grouped_df, 'mode', 'success_rate', 'Success Rate by Mode', 'Success Rate (%)', 'mode_success_rate.png')

    # 平均圧縮率のグラフ
    if 'avg_compression' in grouped_df.columns:
        create_bar_chart(grouped_df, 'mode', 'avg_compression', 'Average Compression by Mode', 'Average Compression Ratio', 'mode_avg_compression.png')

    # スループットのグラフ
    if 'throughput_rps' in grouped_df.columns:
        create_bar_chart(grouped_df, 'mode', 'throughput_rps', 'Throughput by Mode', 'Throughput (req/s)', 'mode_throughput.png')

    # リカバリー成功率のプロット
    recovery_df = pd.DataFrame(recovery_data)
    if not recovery_df.empty:
        recovery_df['date'] = pd.to_datetime(recovery_df['date'])
        recovery_df = recovery_df.sort_values(by='date').reset_index(drop=True)
        recovery_df['date'] = recovery_df['date'].dt.strftime('%Y-%m-%d') # 日付フォーマットを戻す
        create_bar_chart(recovery_df, 'date', 'recovery_success_rate', 'Recovery Success Rate Over Time', 'Recovery Success Rate (%)', 'recovery_rate_plot.png')

    # Markdownレポートの生成
    report_path = output_dir / f"bench_summary_report_{report_date_str}.md" # 日付をファイル名に追加
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"# ベンチマーク結果 ({report_date_str})\n\n") # 日付を見出しに追加
        f.write("## 数値表\n\n")
        f.write(grouped_df[['mode', 'total', 'success_rate', 'avg_compression', 'throughput_rps']].to_markdown(index=False))
        f.write("\n\n")

        f.write("## グラフ\n\n")
        if 'success_rate' in grouped_df.columns:
            f.write("### 成功率\n")
            f.write("![](plots/mode_success_rate.png)\n\n")
        if 'avg_compression' in grouped_df.columns:
            f.write("### 平均圧縮率\n")
            f.write("![](plots/mode_avg_compression.png)\n\n")
        if 'throughput_rps' in grouped_df.columns:
            f.write("### スループット\n")
            f.write("![](plots/mode_throughput.png)\n\n")

        if not recovery_df.empty:
            f.write("## Recovery Success Rate\n\n")
            f.write("This plot shows the percentage of failed cases successfully recovered by fallback strategies over time.\n\n")
            f.write("![](plots/recovery_rate_plot.png)\n\n")

def main():
    parser = argparse.ArgumentParser(description="Generate benchmark plots and reports.")
    parser.add_argument("--date", type=str, help="Specify a single date (YYYY-MM-DD) for the report. Defaults to today.")
    parser.add_argument("--range", nargs=2, type=str, help="Specify a date range (start_date end_date in YYYY-MM-DD) for the report.")
    args = parser.parse_args()

    logs_dir = Path("logs")
    output_base_dir = Path("bench")
    
    target_dates = []
    report_date_str = ""

    if args.date:
        target_dates.append(args.date)
        report_date_str = args.date
    elif args.range:
        start_date = datetime.strptime(args.range[0], "%Y-%m-%d")
        end_date = datetime.strptime(args.range[1], "%Y-%m-%d")
        current_date = start_date
        while current_date <= end_date:
            target_dates.append(current_date.strftime("%Y-%m-%d"))
            current_date += timedelta(days=1)
        report_date_str = f"{args.range[0]}_to_{args.range[1]}"
    else:
        # デフォルトは今日
        target_dates.append(datetime.now().strftime("%Y-%m-%d"))
        report_date_str = datetime.now().strftime("%Y-%m-%d")

    collected_log_files = []
    for date_str in target_dates:
        for log_file in logs_dir.glob(f"*_{date_str}.summary.csv"):
            collected_log_files.append(log_file)

    if not collected_log_files:
        print(f"No summary CSV files found for date(s): {', '.join(target_dates)}")
        return

    generate_plots_and_report(collected_log_files, output_base_dir, report_date_str)
    print(f"Generated plots and report in {output_base_dir.resolve()}")

if __name__ == "__main__":
    main()