from __future__ import annotations

"""
evolution_logger.py

NoStall の進化イベント（success / failure / block / recover）を
JSONL 形式で永続化するロガー。
"""

from datetime import datetime, timedelta
from pathlib import Path
import json
import threading
from typing import List, Dict, Any, Optional


LOG_PATH = Path("logs/dashboard/evolution_memory.jsonl")
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

_lock = threading.Lock()


def log_event(
    event_type: str,
    src: Optional[str] = None,
    dst: Optional[str] = None,
    sr: Optional[float] = None,
    count: Optional[int] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> None:
    """
    成功・失敗・ブロック・回復イベントを JSONL に記録する。

    event_type: "success" | "failure" | "block" | "recover"
    """
    try:
        record: Dict[str, Any] = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "event_type": event_type,
            "src": src or "",
            "dst": dst or "",
            "success_rate": round(float(sr or 0.0), 3),
            "count": int(count or 0),
        }
        if meta:
            record.update(meta)

        with _lock:
            with LOG_PATH.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"[EvolutionLogger] Failed to write event: {e}")


def load_events(hours: Optional[int] = None) -> List[Dict[str, Any]]:
    """
    evolution_memory.jsonl を読み込んで、list[dict] を返す。
    hours が指定されていれば、直近N時間に絞る。
    """
    if not LOG_PATH.exists():
        return []

    now = datetime.now()
    records: List[Dict[str, Any]] = []
    with LOG_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                ts_str = rec.get("timestamp")
                if not ts_str:
                    continue
                ts = datetime.fromisoformat(ts_str)
                if hours is not None and (now - ts) > timedelta(hours=hours):
                    continue
                rec["timestamp"] = ts
                records.append(rec)
            except Exception:
                continue
    return records


def summarize_growth(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    成長指標を簡易集計する。

    戻り値:
      - avg_success_rate
      - active_route_ratio
      - recover_events
      - new_paths
    """
    if not records:
        return {}

    succ_rates = [
        float(r.get("success_rate", 0.0))
        for r in records
        if r.get("event_type") in ("success", "failure")
    ]
    avg_sr = sum(succ_rates) / len(succ_rates) if succ_rates else 0.0

    active_routes = sum(
        1 for r in records if float(r.get("success_rate", 0.0)) > 0.5
    )
    active_ratio = active_routes / max(1, len(records))

    recover_events = sum(1 for r in records if r.get("event_type") == "recover")
    unique_paths = {
        (r.get("src") or "", r.get("dst") or "")
        for r in records
        if r.get("dst")
    }
    new_paths = len(unique_paths)

    return {
        "avg_success_rate": round(avg_sr, 3),
        "active_route_ratio": round(active_ratio, 3),
        "recover_events": recover_events,
        "new_paths": new_paths,
    }


