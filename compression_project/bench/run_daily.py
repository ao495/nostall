import subprocess
from datetime import datetime
from pathlib import Path
import sys
import os

def run_compression_for_mode(mode: str, input_file: Path, output_dir: Path) -> bool:
    """
    指定されたモードで compression_cli.py を実行します。
    """
    print(f"Running compression for mode: {mode}...")
    command = [
        sys.executable, # 現在のPythonインタープリタを使用
        "compression_cli.py",
        "--mode", mode,
        "--input", str(input_file),
        "--output", "both", # CSVとMarkdown両方出力
        "--output-dir", str(output_dir),
        "--recover" # --recover フラグを追加
    ]
    
    try:
        # compression_cli.py は標準エラーに出力するので、それをキャプチャ
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        print(f"Mode {mode} completed successfully.")
        print("Stdout:", result.stdout)
        print("Stderr:", result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error running compression for mode {mode}: {e}", file=sys.stderr)
        print("Stdout:", e.stdout, file=sys.stderr)
        print("Stderr:", e.stderr, file=sys.stderr)
        return False
    except FileNotFoundError:
        print(f"Error: Python executable or compression_cli.py not found. Check your PATH.", file=sys.stderr)
        return False
    except Exception as e:
        print(f"An unexpected error occurred: {e}", file=sys.stderr)
        return False

def run_generate_bench_summary(reports_dir: Path) -> bool:
    """
    generate_bench_summary.py を実行して日次サマリーを生成します。
    """
    print("Generating daily benchmark summary...")
    command = [
        sys.executable,
        "bench/generate_bench_summary.py",
        "--reports-dir", str(reports_dir) # generate_bench_summary.py に引数を渡すことを想定
    ]
    
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        print("Daily benchmark summary generated successfully.")
        print("Stdout:", result.stdout)
        print("Stderr:", result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error generating daily benchmark summary: {e}", file=sys.stderr)
        print("Stdout:", e.stdout, file=sys.stderr)
        print("Stderr:", e.stderr, file=sys.stderr)
        return False
    except FileNotFoundError:
        print(f"Error: generate_bench_summary.py not found. Check the path.", file=sys.stderr)
        return False
    except Exception as e:
        print(f"An unexpected error occurred during summary generation: {e}", file=sys.stderr)
        return False

def main():
    today_str = datetime.now().strftime("%Y-%m-%d")
    reports_dir = Path("bench/reports") / today_str
    reports_dir.mkdir(parents=True, exist_ok=True) # レポートディレクトリを作成

    print(f"Starting daily compression run for {today_str} in {reports_dir}")

    modes = ["standard", "hybrid", "extreme", "auto"]
    input_file = Path("tests/inputs/test_recovery_cases.txt") # 検証用ファイルに変更

    all_successful = True
    for mode in modes:
        if not run_compression_for_mode(mode, input_file, reports_dir):
            all_successful = False
            print(f"Skipping further processing due to failure in mode: {mode}", file=sys.stderr)
            break
    
    if all_successful:
        # generate_bench_summary.py が reports_dir を引数として受け取ることを想定
        if not run_generate_bench_summary(reports_dir):
            all_successful = False
    
    if all_successful:
        print(f"Daily run completed successfully. Results in {reports_dir}")
    else:
        print(f"Daily run completed with errors. Check logs in {reports_dir}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    # 現在の作業ディレクトリをプロジェクトルートに設定 (compression_cli.py を見つけるため)
    # このスクリプトが bench/ にある場合、プロジェクトルートは親ディレクトリ
    project_root = Path(__file__).resolve().parent.parent
    os.chdir(project_root)
    main()
