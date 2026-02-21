#!/usr/bin/env python3
"""
judge.py - NoStall Judge CLI（判断のみ返す）

使い方:
    python judge.py logs/logrun_bundled.jsonl
    
出力:
    JSON（stdout）
    {
        "decision": "observe" | "retry" | "switch_tool" | "stop",
        "reason": "説明文",
        "confidence": 0.0-1.0,
        "metrics": {...}
    }
"""
import sys
import json
from pathlib import Path
from typing import List, Dict

# ルールをインポート（同じディレクトリから）
import importlib.util
rules_path = Path(__file__).parent / "rules.py"
if not rules_path.exists():
    print("❌ rules.py が見つかりません", file=sys.stderr)
    sys.exit(1)

spec = importlib.util.spec_from_file_location("rules", rules_path)
rules_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rules_module)
judge_logic = rules_module.judge

# ライセンスをインポート
license_path = Path(__file__).parent / "license.py"
if license_path.exists():
    spec_license = importlib.util.spec_from_file_location("license", license_path)
    license_module = importlib.util.module_from_spec(spec_license)
    spec_license.loader.exec_module(license_module)
    verify_license = license_module.verify_license
    increment_usage = license_module.increment_usage
else:
    # ライセンスモジュールがない場合は無効化（開発用）
    def verify_license():
        return (True, None)
    def increment_usage():
        return True


def load_jsonl(file_path: str) -> List[Dict]:
    """
    JSONLファイルを読み込む
    
    Args:
        file_path: JSONLファイルのパス
    
    Returns:
        List[Dict]: ログレコードのリスト（時系列順、新しい順にソート）
    """
    path = Path(file_path)
    
    if not path.exists():
        print(f"❌ ファイルが見つかりません: {file_path}", file=sys.stderr)
        sys.exit(1)
    
    logs = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                    logs.append(record)
                except json.JSONDecodeError as e:
                    print(f"⚠️ 行{line_num}のJSON解析エラー: {e}", file=sys.stderr)
                    continue
    except IOError as e:
        print(f"❌ ファイル読み込みエラー: {e}", file=sys.stderr)
        sys.exit(1)
    
    # 時系列順にソート（新しい順）
    # started_at でソート（ISO8601形式）
    logs.sort(key=lambda x: x.get("started_at", ""), reverse=True)
    
    return logs


def main():
    """メインエントリーポイント"""
    if len(sys.argv) < 2:
        print("Usage: python judge.py <jsonl_file>", file=sys.stderr)
        sys.exit(3)
    
    jsonl_file = sys.argv[1]
    
    # ライセンス検証
    is_valid, license_error = verify_license()
    if not is_valid:
        print(f"❌ {license_error}", file=sys.stderr)
        sys.exit(2)
    
    # JSONLを読み込む
    try:
        logs = load_jsonl(jsonl_file)
    except SystemExit:
        sys.exit(3)  # 入力不正
    except Exception as e:
        print(f"❌ 入力エラー: {e}", file=sys.stderr)
        sys.exit(3)
    
    if not logs:
        print("❌ ログが空です", file=sys.stderr)
        sys.exit(3)
    
    # 判断を実行
    try:
        result = judge_logic(logs)
        
        # 使用回数を増やす（ライセンスがある場合）
        increment_usage()
        
        # JSON出力（stdout）
        print(json.dumps(result, ensure_ascii=False, indent=2))
        
        # 終了コード（decision に応じて）
        # observe/retry → 0（正常）、switch_tool/stop → 1（注意喚起）
        if result["decision"] in ["observe", "retry"]:
            sys.exit(0)
        else:
            sys.exit(1)
            
    except Exception as e:
        print(f"❌ 判断エラー: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

