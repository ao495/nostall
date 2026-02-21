# === recovery_manager.py ===
import json
import time
from datetime import datetime
from pathlib import Path

class RecoveryManager:
    """
    Flux Pro 内部NoStall統合モジュール
    再送・監視・ログ管理を担当する。
    """

    def __init__(self, logs_dir="logs", retry_limit=3, cooldown_sec=1.0):
        self.retry_limit = retry_limit
        self.cooldown_sec = cooldown_sec
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(exist_ok=True)
        self.log_file = self.logs_dir / "recovery_log.jsonl"

    def log_event(self, status: str, payload: dict, info: dict = None):
        """各試行結果をJSONLに記録"""
        log_entry = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "status": status,
            "payload_preview": str(payload)[:120],
            "info": info or {}
        }
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

    def detect_stall(self, response: str) -> bool:
        """簡易停滞検知ロジック"""
        if not response or response.strip() == "":
            return True
        # 同一文繰り返し・無限ループ的応答などを検出
        repeated = len(set(response.split())) < len(response.split()) * 0.3
        return repeated

    def retry_send(self, func, payload, *args, **kwargs):
        """
        func: 実際に処理を行う関数（例: 圧縮・通信）
        payload: 入力データ
        """
        attempt = 0
        result = None

        while attempt < self.retry_limit:
            attempt += 1
            try:
                result = func(payload, *args, **kwargs)
                stalled = self.detect_stall(result)

                if stalled:
                    self.log_event("stall_detected", payload, {"attempt": attempt})
                    time.sleep(self.cooldown_sec)
                    continue

                self.log_event("success", payload, {"attempt": attempt})
                return result

            except Exception as e:
                self.log_event("error", payload, {"attempt": attempt, "error": str(e)})
                time.sleep(self.cooldown_sec)

        self.log_event("failed_all_retries", payload, {"attempts": self.retry_limit})
        return result
