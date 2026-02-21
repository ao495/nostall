from __future__ import annotations

"""
avoidance_log_parser.py

Commander のログから `[RouteAvoidance]` 行を抽出し、
「どの経路がどれくらいブロックされているか」を DataFrame として返すヘルパ。
"""

import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd


ROUTE_AVOID_PATTERN = re.compile(
    # 例:
    # [RouteAvoidance] Blocked low-success transition: clarify_mini->rules_mini (sr=0.18, count=12)
    r"\[RouteAvoidance\]\s+Blocked\s+low-success\s+transition:\s+"
    r"(?P<src>[^->\s]+)->(?P<dst>[^\s]+)\s+"
    r"\(sr=(?P<sr>[0-9.]+),\s*count=(?P<count>[0-9]+)\)"
)


def load_route_avoidance_logs(
    path: str | Path = "no_stall_ai/no_stall/logs/commander.log",
    hours: int = 24,
) -> pd.DataFrame:
    """
    直近 N 時間の [RouteAvoidance] ログをパースして DataFrame に変換する。

    Parameters
    ----------
    path : str | Path
        commander.log のパス
    hours : int
        解析対象とする過去時間（時間単位）

    Returns
    -------
    pd.DataFrame
        columns: ["timestamp", "src", "dst", "success_rate", "count"]
    """
    log_path = Path(path)
    if not log_path.exists():
        return pd.DataFrame(columns=["timestamp", "src", "dst", "success_rate", "count"])

    cutoff = datetime.now() - timedelta(hours=hours)
    rows = []

    try:
        with log_path.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if "[RouteAvoidance]" not in line:
                    continue

                m = ROUTE_AVOID_PATTERN.search(line)
                if not m:
                    continue

                src = m.group("src")
                dst = m.group("dst")
                try:
                    sr = float(m.group("sr"))
                except Exception:
                    sr = 0.0
                try:
                    count = int(m.group("count"))
                except Exception:
                    count = 0

                # 行頭にタイムスタンプらしきものがあれば使う（例: [2025-12-02 12:34:56] ...）
                ts_match = re.match(r"\[(?P<ts>[^]]+)\]", line)
                if ts_match:
                    ts_str = ts_match.group("ts")
                    try:
                        ts = datetime.fromisoformat(ts_str)
                    except Exception:
                        ts = datetime.now()
                else:
                    ts = datetime.now()

                if ts < cutoff:
                    continue

                rows.append(
                    {
                        "timestamp": ts,
                        "src": src,
                        "dst": dst,
                        "success_rate": sr,
                        "count": count,
                    }
                )
    except Exception:
        return pd.DataFrame(columns=["timestamp", "src", "dst", "success_rate", "count"])

    if not rows:
        return pd.DataFrame(columns=["timestamp", "src", "dst", "success_rate", "count"])

    df = pd.DataFrame(rows)
    df.sort_values("timestamp", inplace=True)
    return df


