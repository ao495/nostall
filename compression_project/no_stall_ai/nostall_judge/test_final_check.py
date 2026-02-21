#!/usr/bin/env python3
"""
test_final_check.py - Day 2最終動作確認（3分テスト）

使い方:
    python test_final_check.py
"""
import sys
import json
import subprocess
from pathlib import Path
from datetime import datetime, timezone, timedelta

def run_judge(jsonl_file: str) -> tuple[int, str]:
    """judge.pyを実行して終了コードと出力を返す"""
    try:
        script_dir = Path(__file__).parent
        judge_path = script_dir / "judge.py"
        result = subprocess.run(
            [sys.executable, str(judge_path), jsonl_file],
            cwd=str(script_dir),
            capture_output=True,
            text=True,
            timeout=10
        )
        return (result.returncode, result.stdout + result.stderr)
    except Exception as e:
        return (-1, str(e))

def test_1_license_boundary():
    """テスト1: ライセンス境界"""
    print("[TEST 1] ライセンス境界")
    
    # 期限が今日 → 通る
    license_path = Path.home() / ".nostall_license"
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
    
    # 今日の期限でテスト
    test_license = {
        "license_key": "test-boundary",
        "issued_at": today,
        "expires_at": tomorrow,
        "max_judgments_per_month": 100
    }
    license_path.write_text(json.dumps(test_license, indent=2))
    
    sample_logs = Path(__file__).parent / "sample_logs.jsonl"
    exit_code, output = run_judge(str(sample_logs))
    if exit_code == 0 or exit_code == 1:  # 正常または注意喚起
        print("  [OK] expires_at = 明日 -> 通る")
    else:
        print(f"  [NG] expires_at = 明日 -> exit {exit_code}")
    
    # 昨日の期限でテスト
    test_license["expires_at"] = yesterday
    license_path.write_text(json.dumps(test_license, indent=2))
    
    sample_logs = Path(__file__).parent / "sample_logs.jsonl"
    exit_code, output = run_judge(str(sample_logs))
    if exit_code == 2:
        print("  [OK] expires_at = 昨日 -> exit 2")
    else:
        print(f"  [NG] expires_at = 昨日 -> exit {exit_code} (期待値: 2)")
    
    print()

def test_2_monthly_reset():
    """テスト2: 月次リセット"""
    print("[TEST 2] 月次リセット")
    
    usage_path = Path.home() / ".nostall_usage.json"
    
    # 前月だけ入れてテスト
    now = datetime.now(timezone.utc)
    if now.month == 1:
        prev_month = f"{now.year - 1}-12"
    else:
        prev_month = f"{now.year}-{now.month - 1:02d}"
    
    usage_path.write_text(json.dumps({prev_month: 999}, indent=2))
    
    # 実行後、前月が消えているか確認
    sample_logs = Path(__file__).parent / "sample_logs.jsonl"
    exit_code, output = run_judge(str(sample_logs))
    if usage_path.exists():
        usage = json.loads(usage_path.read_text())
        if prev_month not in usage:
            print("  [OK] 前月が自動削除される")
        else:
            print("  [NG] 前月が残っている")
    else:
        print("  [OK] 使用回数ファイルが作成される")
    
    print()

def test_3_usage_limit():
    """テスト3: 使用回数上限"""
    print("[TEST 3] 使用回数上限")
    
    license_path = Path.home() / ".nostall_license"
    usage_path = Path.home() / ".nostall_usage.json"
    
    # ライセンスを上限1回に設定
    now = datetime.now(timezone.utc)
    current_month = now.strftime("%Y-%m")
    test_license = {
        "license_key": "test-limit",
        "issued_at": now.strftime("%Y-%m-%d"),
        "expires_at": (now + timedelta(days=30)).strftime("%Y-%m-%d"),
        "max_judgments_per_month": 1
    }
    license_path.write_text(json.dumps(test_license, indent=2))
    
    # 既に1回使用済みにする
    usage_path.write_text(json.dumps({current_month: 1}, indent=2))
    
    # 2回目実行 → exit 2
    sample_logs = Path(__file__).parent / "sample_logs.jsonl"
    exit_code, output = run_judge(str(sample_logs))
    if exit_code == 2:
        print("  [OK] 使用上限到達 -> exit 2")
    else:
        print(f"  [NG] 使用上限到達 -> exit {exit_code} (期待値: 2)")
    
    print()

def test_4_input_error():
    """テスト4: 入力エラー"""
    print("[TEST 4] 入力エラー")
    
    # 空ファイル
    empty_file = Path("test_empty.jsonl")
    empty_file.write_text("")
    
    exit_code, output = run_judge(str(empty_file))
    if exit_code == 3:
        print("  [OK] 空ファイル -> exit 3")
    else:
        print(f"  [NG] 空ファイル -> exit {exit_code} (期待値: 3)")
    
    empty_file.unlink()
    
    # 壊れたJSONL
    broken_file = Path("test_broken.jsonl")
    broken_file.write_text("{invalid json}\n{also invalid}")
    
    exit_code, output = run_judge(str(broken_file))
    # JSONL解析失敗は警告だけ出て、続行する可能性があるので、exit 3 or 1
    if exit_code in [1, 3]:
        print(f"  [OK] 壊れたJSONL -> exit {exit_code}")
    else:
        print(f"  [NG] 壊れたJSONL -> exit {exit_code} (期待値: 1 or 3)")
    
    broken_file.unlink()
    
    print()

def main():
    """メイン"""
    print("=" * 50)
    print("NoStall Judge CLI - 最終動作確認テスト")
    print("=" * 50)
    print()
    
    # スクリプトのディレクトリに移動
    script_dir = Path(__file__).parent
    import os
    os.chdir(script_dir)
    
    # サンプルログが存在するか確認
    sample_logs = script_dir / "sample_logs.jsonl"
    if not sample_logs.exists():
        print(f"[ERROR] sample_logs.jsonl が見つかりません: {sample_logs}", file=sys.stderr)
        sys.exit(1)
    
    # 各テストを実行
    test_1_license_boundary()
    test_2_monthly_reset()
    test_3_usage_limit()
    test_4_input_error()
    
    print("=" * 50)
    print("テスト完了")
    print("=" * 50)

if __name__ == "__main__":
    main()

