"""
utils.py
ログ出力・JSON入出力などの共通処理を提供します。
"""

import json
import os
from datetime import datetime
from pathlib import Path

def _log_file_path() -> Path:
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")
    return logs_dir / f"devcycle_{date_str}.log"

def log_event(message: str) -> None:
    """
    イベントを日付付きログファイルに書き出し、VERBOSE=1 の場合は標準出力にも表示する。
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_line = f"{timestamp} {message}"
    if os.getenv("VERBOSE") == "1":
        print(log_line)
    try:
        with _log_file_path().open("a", encoding="utf-8") as log_file:
            log_file.write(log_line + "\n")
    except Exception:
        print(f"[utils] Failed to write log: {log_line}")

def save_json(data: dict, filename: str) -> None:
    """
    data を JSON ファイルに保存し、ログを出力します。
    """
    try:
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        log_event(f"[utils] JSON saved to {filename}")
    except Exception as e:
        log_event(f"[utils] Failed to save {filename}: {e}")

def load_json(filename: str) -> dict | None:
    """
    JSON ファイルを読み込んで返します。失敗した場合はログを出力して None を返します。
    """
    try:
        with open(filename, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        log_event(f"[utils] Failed to load {filename}: {e}")
        return None

def nostall_recovery() -> None:
    """
    NoStall連携ポイント: エラー発生時に復旧処理を行うためのスタブ。
    現状はログ出力のみ行います。
    """
    log_event("[nostall_recovery] Recovery triggered (stub).")

def record_metrics(metrics: dict, filename: str = "reports/metrics.csv") -> None:
    """
    圧縮率・再送率・成功率などのメトリクスをCSVに追記します。
    """
    os.makedirs("reports", exist_ok=True)
    header_needed = not os.path.exists(filename)
    try:
        with open(filename, "a", encoding="utf-8") as f:
            if header_needed:
                f.write(",".join(metrics.keys()) + "\n")
            f.write(",".join(str(metrics[k]) for k in metrics.keys()) + "\n")
        log_event(f"[utils] Metrics recorded: {metrics}")
    except Exception as e:
        log_event(f"[utils] Failed to record metrics: {e}")
