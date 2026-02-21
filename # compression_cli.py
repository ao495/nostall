# compression_cli.py
# Step 1: 圧縮形式の自動判定（骨組み）

import sys
import argparse
import re
import json
import csv
from pathlib import Path

def detect_format(text):
    """入力テキストの形式を推定する"""
    if is_json(text):
        return "JSON"
    elif is_csv(text):
        return "CSV"
    elif is_markdown(text):
        return "Markdown"
    else:
        return "Plain"

def is_json(text):
    try:
        json.loads(text)
        return True
    except Exception:
        return False

def is_csv(text):
    try:
        lines = text.splitlines()
        sample = lines[:5]
        reader = csv.reader(sample)
        parsed = list(reader)
        return all(len(row) > 1 for row in parsed)
    except Exception:
        return False

def is_markdown(text):
    # Markdown表や箇条書きが含まれているか
    return bool(re.search(r"^\|.*\|$|^\s*[-*+] ", text, re.MULTILINE))

def read_input(args):
    if args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            return f.read()
    elif args.text:
        return args.text
    else:
        print("エラー: テキストまたはファイルを指定してください")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="入力の形式を自動判定するツール")
    parser.add_argument("--file", help="テキストファイルのパス")
    parser.add_argument("--text", help="直接渡すテキスト")
    args = parser.parse_args()

    input_text = read_input(args)
    format_name = detect_format(input_text)

    print(f"[形式判定] 入力は {format_name} と判定されました")

if __name__ == "__main__":
    main()
import json
import csv
import io

def compress_json(text: str) -> str:
    try:
        obj = json.loads(text)
        return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    except json.JSONDecodeError:
        return text

def compress_csv(text: str) -> str:
    try:
        reader = csv.reader(io.StringIO(text))
        output = io.StringIO()
        writer = csv.writer(output, lineterminator='\n')
        for row in reader:
            writer.writerow(row)
        return output.getvalue().strip()
    except Exception:
        return text

def compress_markdown(text: str) -> str:
    lines = text.splitlines()
    compressed_lines = []
    for line in lines:
        line = line.strip()
        if line.startswith("|") and line.endswith("|"):
            line = '|'.join(cell.strip() for cell in line.split('|'))
        compressed_lines.append(line)
    return '\n'.join(compressed_lines)

def compress_plain(text: str) -> str:
    return text.strip()

def compress_by_type(text: str, fmt: str) -> str:
    if fmt == 'json':
        return compress_json(text)
    elif fmt == 'csv':
        return compress_csv(text)
    elif fmt == 'markdown':
        return compress_markdown(text)
    else:
        return compress_plain(text)
