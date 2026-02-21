import os
import json
import sqlite3
import threading
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


# ---- 設定 --------------------------------------------------------


@dataclass
class LoggerConfig:
    base_dir: Path          # no_stall_ai のパスを渡す想定
    db_name: str = "logger.db"
    logs_dir_name: str = "data/logs"
    ping_interval_sec: int = 5  # LightPing 間隔（秒）


# ---- ユーティリティ ----------------------------------------------


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


# ---- LoggerMini 本体 ----------------------------------------------


class LoggerMini:
    """
    NoStall 用の共通ロガー Mini（STEP1：コア機能）
    - JSONL と SQLite の両方に書き込むハイブリッド構成
    - ここでは「イベントの受け口」と「保存」だけを担当
      （解析は PatternDetectMini 側で担当する前提）
    """

    def __init__(self, config: LoggerConfig):
        self.config = config
        self.base_dir = config.base_dir

        # パス準備
        self.data_dir = self.base_dir / "data"
        self.logs_root = self.data_dir / "logs"
        self.db_path = self.data_dir / config.db_name

        # JSONL サブディレクトリ
        self.actions_dir = self.logs_root / "actions"
        self.commands_dir = self.logs_root / "commands"
        self.errors_dir = self.logs_root / "errors"
        self.navigation_dir = self.logs_root / "navigation"
        self.minis_dir = self.logs_root / "minis"

        self._init_dirs()
        self._init_db()

        # LightPing 用
        self._ping_thread: Optional[threading.Thread] = None
        self._ping_stop_event = threading.Event()

    # ---- 初期化系 -------------------------------------------------

    def _init_dirs(self) -> None:
        ensure_dir(self.data_dir)
        ensure_dir(self.logs_root)
        ensure_dir(self.actions_dir)
        ensure_dir(self.commands_dir)
        ensure_dir(self.errors_dir)
        ensure_dir(self.navigation_dir)
        ensure_dir(self.minis_dir)

    def _init_db(self) -> None:
        """
        最小限のテーブルだけ作る。
        詳細な集計テーブルは後で追加しやすいように events をベースに。
        """
        conn = sqlite3.connect(self.db_path)
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts_utc      TEXT NOT NULL,
                    event_type  TEXT NOT NULL,
                    category    TEXT NOT NULL,
                    source      TEXT,
                    payload_json TEXT NOT NULL
                )
                """
            )
            cur.execute(
                "CREATE INDEX IF NOT EXISTS idx_events_type_ts "
                "ON events(event_type, ts_utc)"
            )
            conn.commit()
        finally:
            conn.close()

    # ---- 内部: 書き込み共通処理 ----------------------------------

    def _append_jsonl(self, subdir: Path, record: Dict[str, Any]) -> None:
        ts = datetime.now(timezone.utc)
        filename = ts.strftime("%Y%m%d") + ".jsonl"
        file_path = subdir / filename
        line = json.dumps(record, ensure_ascii=False)
        with file_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    def _insert_db(
        self,
        event_type: str,
        category: str,
        payload: Dict[str, Any],
        source: Optional[str] = None,
    ) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO events (ts_utc, event_type, category, source, payload_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (utc_now_iso(), event_type, category, source, json.dumps(payload, ensure_ascii=False)),
            )
            conn.commit()
        finally:
            conn.close()

    # ---- 公開 API：汎用 -------------------------------------------

    def log_event(
        self,
        event_type: str,
        category: str,
        payload: Dict[str, Any],
        source: Optional[str] = None,
    ) -> None:
        """
        最低限これさえあれば何でもログれる。
        他の log_* はこれのラッパー。
        """
        record = {
            "ts_utc": utc_now_iso(),
            "event_type": event_type,
            "category": category,
            "source": source,
            "payload": payload,
        }

        # JSONL
        # カテゴリに応じてサブディレクトリを切り替える
        subdir = {
            "action": self.actions_dir,
            "command": self.commands_dir,
            "error": self.errors_dir,
            "navigation": self.navigation_dir,
            "mini": self.minis_dir,
        }.get(category, self.logs_root)

        self._append_jsonl(subdir, record)

        # SQLite
        self._insert_db(event_type, category, payload, source)

    # ---- 公開 API：コマンド系 ------------------------------------

    def log_command(
        self,
        command: str,
        cwd: Optional[str] = None,
        exit_code: Optional[int] = None,
        stderr: Optional[str] = None,
        shell: Optional[str] = None,
    ) -> None:
        payload = {
            "command": command,
            "cwd": cwd or os.getcwd(),
            "exit_code": exit_code,
            "stderr": stderr,
            "shell": shell,
        }
        self.log_event("command_exec", "command", payload, source=shell or "shell")

    # ---- 公開 API：エラー系 --------------------------------------

    def log_error(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        source: Optional[str] = None,
    ) -> None:
        payload = {
            "message": message,
            "context": context or {},
        }
        self.log_event("error", "error", payload, source=source)

    # ---- 公開 API：ナビ/フォルダ ---------------------------------

    def log_navigation(
        self,
        path: str,
        reason: str = "cd",
        source: Optional[str] = None,
    ) -> None:
        payload = {
            "path": path,
            "reason": reason,
        }
        self.log_event("navigation", "navigation", payload, source=source or "shell")

    # ---- 公開 API：Mini 使用状況 ---------------------------------

    def log_mini_usage(
        self,
        mini_name: str,
        task: str,
        status: str = "ok",
        latency_ms: Optional[float] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload = {
            "mini_name": mini_name,
            "task": task,
            "status": status,
            "latency_ms": latency_ms,
            "meta": meta or {},
        }
        self.log_event("mini_usage", "mini", payload, source=mini_name)

    # ---- LightPing（常駐の心拍ログ） -----------------------------

    def start_light_ping(self, context_provider: Optional[Any] = None) -> None:
        """
        5秒おきに「今何してるか」をざっくり記録する。
        context_provider は optional で、
        - 現在のプロジェクト
        - アクティブ Mini
        - 状態（idle / busy）
        などを返すコールバックを想定。
        """
        if self._ping_thread and self._ping_thread.is_alive():
            return  # すでに起動済み

        self._ping_stop_event.clear()
        self._ping_thread = threading.Thread(
            target=self._light_ping_loop,
            args=(context_provider,),
            daemon=True,
        )
        self._ping_thread.start()

    def stop_light_ping(self) -> None:
        self._ping_stop_event.set()
        if self._ping_thread:
            self._ping_thread.join(timeout=2)

    def _light_ping_loop(self, context_provider: Optional[Any]) -> None:
        while not self._ping_stop_event.is_set():
            try:
                context = {}
                if context_provider is not None:
                    try:
                        context = context_provider()
                    except Exception as e:  # noqa: BLE001
                        context = {"provider_error": str(e)}

                payload = {
                    "status": "alive",
                    "context": context,
                }
                self.log_event("ping", "action", payload, source="logger_mini")
            except Exception as e:  # noqa: BLE001
                # ping 自体の失敗はログを試みるが、ループは止めない
                try:
                    self.log_error(f"light_ping_failed: {e}", source="logger_mini")
                except Exception:
                    pass
            finally:
                time.sleep(self.config.ping_interval_sec)

    # ---- 簡易サマリ ----------------------------------------------

    def get_summary_today(self) -> Dict[str, Any]:
        """
        「とりあえず今日どれくらいログがあるか？」をざっくり確認する用。
        PatternDetectMini ができるまでは軽いモニタとして使える。
        """
        today_prefix = datetime.now(timezone.utc).strftime("%Y%m%d")
        summary = {}

        for name, subdir in [
            ("actions", self.actions_dir),
            ("commands", self.commands_dir),
            ("errors", self.errors_dir),
            ("navigation", self.navigation_dir),
            ("minis", self.minis_dir),
        ]:
            count = 0
            file_path = subdir / f"{today_prefix}.jsonl"
            if file_path.exists():
                with file_path.open("r", encoding="utf-8") as f:
                    for _ in f:
                        count += 1
            summary[name] = count

        return {
            "date": today_prefix,
            "summary": summary,
        }


# ---- 単体テスト用エントリポイント ---------------------------------


def _demo() -> None:
    """
    単体で動かしたいとき用の簡単デモ
    """
    base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai を想定
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))

    logger.log_command("git status", cwd=str(base_dir), exit_code=0, shell="powershell")
    logger.log_error("sample error", {"detail": "something went wrong"}, source="demo")
    logger.log_navigation(str(base_dir / "no_stall"), reason="cd demo")
    logger.log_mini_usage("demo_mini", "test_task", latency_ms=123.4)

    print("Today summary:", logger.get_summary_today())


if __name__ == "__main__":
    _demo()











