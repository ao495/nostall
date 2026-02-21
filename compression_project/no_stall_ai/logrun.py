#!/usr/bin/env python3
"""
logrun.py - コマンド実行ロガー（最小版）

使い方:
    python logrun.py "your_command_here"
    
出力:
    logs/logrun/{run_id}.json
"""
import sys
import subprocess
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

def run_and_log(command: str) -> dict:
    """
    コマンドを実行し、結果をログに記録する
    
    Returns:
        dict: ログレコード
    """
    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    
    # 実行
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=3600  # 1時間タイムアウト
        )
        exit_code = result.returncode
        error_type = None
        
    except subprocess.TimeoutExpired:
        exit_code = -1
        error_type = "TimeoutExpired"
        
    except PermissionError as e:
        exit_code = -1
        error_type = "PermissionError"
        
    except Exception as e:
        exit_code = -1
        error_type = type(e).__name__
    
    ended_at = datetime.now(timezone.utc)
    
    # ログレコード構築
    log_record = {
        "run_id": run_id,
        "command": command,
        "status": "success" if exit_code == 0 else "error",
        "exit_code": exit_code,
        "error_type": error_type,
        "started_at": started_at.isoformat(),
        "ended_at": ended_at.isoformat()
    }
    
    # ログディレクトリ作成
    log_dir = Path("logs") / "logrun"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # ログファイル保存
    log_file = log_dir / f"{run_id}.json"
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(log_record, f, ensure_ascii=False, indent=2)
    
    # 標準出力にも出力（確認用）
    print(json.dumps(log_record, ensure_ascii=False, indent=2))
    
    return log_record

def main():
    """メインエントリーポイント"""
    if len(sys.argv) < 2:
        print("Usage: python logrun.py <command>", file=sys.stderr)
        sys.exit(1)
    
    command = " ".join(sys.argv[1:])
    log_record = run_and_log(command)
    
    # 終了コードは元のコマンドのものを返す
    sys.exit(log_record["exit_code"])

if __name__ == "__main__":
    main()


