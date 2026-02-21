import argparse
import subprocess
from datetime import datetime
from pathlib import Path
import sys
import os
import json
import re

def run_compression_for_mode(mode: str, input_file: Path, output_dir: Path, run_tag: str) -> bool:
    """
    指定されたモードで compression_cli.py を実行します。
    """
    print(f"Running compression for mode: {mode}...")
    command = [
        sys.executable, # 現在のPythonインタープリタを使用
        "compression_cli.py",
        "--mode", mode,
        "--input", str(input_file),
        "--output-dir", str(output_dir),
        "--run-tag", run_tag,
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

def _normalize_run_tag(raw_tag: str | None, fallback: str) -> str:
    if not raw_tag:
        return fallback

    tag = raw_tag.strip()
    tag = re.sub(r"[^0-9A-Za-z_-]+", "-", tag)
    tag = tag.strip("-")
    return tag or fallback


def main(run_tag: str | None = None):
    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    default_tag = now.strftime("%H-%M-%S")
    normalized_tag = _normalize_run_tag(run_tag, default_tag)

    base_reports_dir = Path("bench/reports")
    combined_tag = f"{today_str}_{normalized_tag}"
    reports_dir = base_reports_dir / combined_tag
    reports_dir.mkdir(parents=True, exist_ok=True) # レポートディレクトリを作成

    print(f"Starting daily compression run for {today_str} ({normalized_tag}) in {reports_dir}")

    modes = ["ai", "human", "common"]
    # input_file = Path("tests/inputs/stress_test_recovery.jsonl") # JSONLファイル

    # JSONLファイルを読み込み、broken_text を抽出
    input_data = []
    with open(Path("tests/inputs/stress_test_recovery.jsonl"), "r", encoding="utf-8") as f:
        for line in f:
            try:
                json_obj = json.loads(line)
                if "broken_text" in json_obj:
                    input_data.append(json_obj["broken_text"])
            except json.JSONDecodeError as e:
                print(f"Error decoding JSONL line: {line.strip()} - {e}", file=sys.stderr)
                sys.exit(1)

    # 抽出したテキストデータを一時ファイルに書き込む
    temp_input_file = reports_dir / "temp_input.txt"
    with open(temp_input_file, "w", encoding="utf-8") as f:
        for text in input_data:
            f.write(text + "\n")

    all_successful = True
    for mode in modes:
        if not run_compression_for_mode(mode, temp_input_file, base_reports_dir, combined_tag): # temp_input_file を渡す
            all_successful = False
            print(f"Skipping further processing due to failure in mode: {mode}", file=sys.stderr)
            break
    

    
    if all_successful:
        print(f"Daily run completed successfully. Results in {reports_dir}")
    else:
        print(f"Daily run completed with errors. Check logs in {reports_dir}", file=sys.stderr)
        sys.exit(1)

    # 一時ファイルを削除
    if temp_input_file.exists():
        os.remove(temp_input_file)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run compression batches with unique log directories.")
    parser.add_argument("--run-tag", help="Optional suffix to distinguish runs executed on the same day.")
    args = parser.parse_args()

    # ���݂̍�ƃf�B���N�g�����v���W�F�N�g���[�g�ɐݒ� (compression_cli.py �������邽��)
    # ���̃X�N���v�g�� bench/ �ɂ���ꍇ�A�v���W�F�N�g���[�g�͐e�f�B���N�g��
    project_root = Path(__file__).resolve().parent.parent
    os.chdir(project_root)
    main(run_tag=args.run_tag)
