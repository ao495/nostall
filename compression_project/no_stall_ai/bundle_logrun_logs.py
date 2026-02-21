#!/usr/bin/env python3
"""
bundle_logrun_logs.py - logrunログをJSONLに束ねる

使い方:
    python bundle_logrun_logs.py [--output output.jsonl]
    
出力:
    logs/logrun_bundled.jsonl (デフォルト)
"""
import sys
import json
from pathlib import Path
from datetime import datetime

def bundle_logs(output_file: str = None) -> int:
    """
    logrunログディレクトリ内の全JSONファイルを1つのJSONLファイルに束ねる
    
    Args:
        output_file: 出力ファイルパス（Noneの場合は logs/logrun_bundled.jsonl）
    
    Returns:
        int: 束ねたレコード数
    """
    log_dir = Path("logs") / "logrun"
    
    if not log_dir.exists():
        print(f"❌ ログディレクトリが見つかりません: {log_dir}", file=sys.stderr)
        return 0
    
    # JSONファイルを取得（run_id順 = ファイル名順）
    json_files = sorted(log_dir.glob("*.json"))
    
    if not json_files:
        print(f"💡 ログファイルが見つかりません: {log_dir}", file=sys.stderr)
        return 0
    
    # 出力ファイルパス決定
    if output_file is None:
        output_file = str(Path("logs") / "logrun_bundled.jsonl")
    
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # JSONLに束ねる
    record_count = 0
    with open(output_path, "w", encoding="utf-8") as f:
        for json_file in json_files:
            try:
                with open(json_file, "r", encoding="utf-8") as jf:
                    record = json.load(jf)
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
                    record_count += 1
            except (json.JSONDecodeError, IOError) as e:
                print(f"⚠️ ファイル読み込みエラー: {json_file} ({e})", file=sys.stderr)
                continue
    
    print(f"✅ {record_count}件のログを {output_path} に束ねました")
    return record_count

def main():
    """メインエントリーポイント"""
    output_file = None
    
    if len(sys.argv) > 1:
        if sys.argv[1] in ["-h", "--help"]:
            print("Usage: python bundle_logrun_logs.py [--output output.jsonl]")
            sys.exit(0)
        elif sys.argv[1] == "--output" and len(sys.argv) > 2:
            output_file = sys.argv[2]
        else:
            output_file = sys.argv[1]
    
    count = bundle_logs(output_file)
    sys.exit(0 if count > 0 else 1)

if __name__ == "__main__":
    main()


