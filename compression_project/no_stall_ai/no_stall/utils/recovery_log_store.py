"""
recovery_log_store.py
SQLiteベースのRecoveryLogストア

復旧アクションの実行履歴を記録し、成功率ベースの最適化に利用する。
"""
from __future__ import annotations

import sqlite3
import threading
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

# DBパス: logs/recovery/recovery_log.db
BASE_DIR = Path(__file__).resolve().parents[2]  # no_stall_ai
DB_PATH = BASE_DIR / "logs" / "recovery" / "recovery_log.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

_lock = threading.Lock()


def _get_conn() -> sqlite3.Connection:
    """SQLite接続を取得（スレッドセーフ）"""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """テーブルがなければ作成"""
    with _lock:
        conn = _get_conn()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS recovery_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    mini TEXT NOT NULL,
                    error_code TEXT NOT NULL,
                    detected_by TEXT,
                    action TEXT NOT NULL,
                    success INTEGER NOT NULL,
                    duration_ms INTEGER,
                    meta TEXT
                );
                """
            )
            # インデックスを追加（検索高速化）
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_mini_error 
                ON recovery_log(mini, error_code);
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_action 
                ON recovery_log(action);
                """
            )
            conn.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_timestamp 
                ON recovery_log(timestamp);
                """
            )
            conn.commit()
        finally:
            conn.close()


def log_event(
    *,
    timestamp: str,
    mini: str,
    error_code: str,
    action: str,
    success: bool,
    detected_by: Optional[str] = None,
    duration_ms: Optional[int] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> None:
    """
    復旧トライ1件を記録
    
    Parameters
    ----------
    timestamp : str
        ISO形式のタイムスタンプ
    mini : str
        Mini名（例: "ClarifyMini"）
    error_code : str
        エラーコード（例: "Errno10048"）
    action : str
        実行したアクションID（例: "kill_process_on_port"）
    success : bool
        成功したかどうか
    detected_by : str, optional
        検出元（例: "ErrorDetectMini", "FixMini"）
    duration_ms : int, optional
        実行時間（ミリ秒）
    meta : dict, optional
        追加メタデータ（JSON文字列として保存）
    """
    with _lock:
        conn = _get_conn()
        try:
            meta_str = json.dumps(meta) if meta else None
            conn.execute(
                """
                INSERT INTO recovery_log (
                    timestamp, mini, error_code, detected_by,
                    action, success, duration_ms, meta
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp,
                    mini,
                    error_code,
                    detected_by,
                    action,
                    1 if success else 0,
                    duration_ms,
                    meta_str,
                ),
            )
            conn.commit()
        finally:
            conn.close()


def get_action_stats(
    *,
    mini: Optional[str] = None,
    error_code: Optional[str] = None,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """
    action ごとの成功率を返す
    
    Parameters
    ----------
    mini : str, optional
        Mini名でフィルタ
    error_code : str, optional
        エラーコードでフィルタ
    limit : int
        返す件数の上限
    
    Returns
    -------
    List[Dict[str, Any]]
        アクションごとの統計情報
        [
            {
                "action": "kill_process_on_port",
                "total": 10,
                "success_count": 8,
                "success_rate": 80.0
            },
            ...
        ]
    """
    where = []
    params: List[Any] = []

    if mini:
        where.append("mini = ?")
        params.append(mini)
    if error_code:
        where.append("error_code = ?")
        params.append(error_code)

    where_clause = ""
    if where:
        where_clause = "WHERE " + " AND ".join(where)

    query = f"""
        SELECT
            action,
            COUNT(*) AS total,
            SUM(success) AS success_count,
            ROUND(SUM(success) * 100.0 / COUNT(*), 2) AS success_rate
        FROM recovery_log
        {where_clause}
        GROUP BY action
        HAVING total >= 1
        ORDER BY success_rate DESC, total DESC
        LIMIT ?
    """
    params.append(limit)

    with _lock:
        conn = _get_conn()
        try:
            cur = conn.execute(query, params)
            rows = cur.fetchall()
        finally:
            conn.close()

    return [dict(r) for r in rows]


def get_recent_events(limit: int = 50) -> List[Dict[str, Any]]:
    """
    直近のログをダッシュボード用に取得
    
    Parameters
    ----------
    limit : int
        取得件数
    
    Returns
    -------
    List[Dict[str, Any]]
        直近の復旧ログ
    """
    with _lock:
        conn = _get_conn()
        try:
            cur = conn.execute(
                """
                SELECT *
                FROM recovery_log
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cur.fetchall()
        finally:
            conn.close()
    
    result = []
    for row in rows:
        r = dict(row)
        # metaをJSONからdictに復元
        if r.get("meta"):
            try:
                r["meta"] = json.loads(r["meta"])
            except (json.JSONDecodeError, TypeError):
                pass
        result.append(r)
    
    return result




