# cluster_manager/memory_manager.py
"""
memory_manager.py
Miniの状態・統計・イベントを記録する"脳"を作る
"""
from __future__ import annotations
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parents[1]
MEMORY_DIR = ROOT_DIR / ".nostall" / "memory"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)

STATE_FILE = MEMORY_DIR / "cluster_state.json"
MINI_STATS_FILE = MEMORY_DIR / "mini_stats.json"
USAGE_FILE = MEMORY_DIR / "usage_history.json"


def _load_json(path: Path, default):
    """JSONファイルを読み込む"""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data):
    """JSONファイルに保存"""
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ───────────────────────────────────────────────
#  Mini Stats (回復 / 進化の判断材料）
# ───────────────────────────────────────────────

def log_mini_status(mini_id: str, role: str, status: str, latency: Optional[float] = None):
    """Miniの状態を記録"""
    stats = _load_json(MINI_STATS_FILE, {})
    
    if mini_id not in stats:
        stats[mini_id] = {
            "role": role,
            "created_at": time.time(),
            "restart_count": 0,
            "errors": 0,
            "usage": 0,
            "latency_avg": None,
            "last_seen": None,
        }
    
    stats[mini_id]["last_seen"] = time.time()
    
    if latency is not None:
        old = stats[mini_id].get("latency_avg")
        stats[mini_id]["latency_avg"] = latency if old is None else (old * 0.7 + latency * 0.3)
    
    if status == "error":
        stats[mini_id]["errors"] += 1
    
    _save_json(MINI_STATS_FILE, stats)


def get_mini_stats(mini_id: Optional[str] = None) -> Dict:
    """Miniの統計を取得"""
    stats = _load_json(MINI_STATS_FILE, {})
    if mini_id:
        return stats.get(mini_id, {})
    return stats


def increment_mini_usage(mini_id: str):
    """Miniの使用回数を増やす"""
    stats = _load_json(MINI_STATS_FILE, {})
    if mini_id not in stats:
        stats[mini_id] = {
            "role": "unknown",
            "created_at": time.time(),
            "restart_count": 0,
            "errors": 0,
            "usage": 0,
            "latency_avg": None,
            "last_seen": None,
        }
    stats[mini_id]["usage"] = stats[mini_id].get("usage", 0) + 1
    stats[mini_id]["last_seen"] = time.time()
    _save_json(MINI_STATS_FILE, stats)


def increment_mini_restart_count(mini_id: str):
    """Miniの再起動回数を増やす"""
    stats = _load_json(MINI_STATS_FILE, {})
    if mini_id not in stats:
        stats[mini_id] = {
            "role": "unknown",
            "created_at": time.time(),
            "restart_count": 0,
            "errors": 0,
            "usage": 0,
            "latency_avg": None,
            "last_seen": None,
        }
    stats[mini_id]["restart_count"] = stats[mini_id].get("restart_count", 0) + 1
    _save_json(MINI_STATS_FILE, stats)


# ───────────────────────────────────────────────
# Usage logs（繁忙時間帯の分析など用）
# ───────────────────────────────────────────────

def log_usage(event: str, mini_id: Optional[str] = None, details: Optional[Dict] = None):
    """使用ログを記録"""
    logs = _load_json(USAGE_FILE, [])
    log_entry = {
        "event": event,
        "mini_id": mini_id,
        "timestamp": datetime.utcnow().isoformat()
    }
    if details:
        log_entry["details"] = details
    logs.append(log_entry)
    
    # 最新1000件のみ保持
    if len(logs) > 1000:
        logs = logs[-1000:]
    
    _save_json(USAGE_FILE, logs)


def get_usage_history(limit: int = 100) -> List[Dict]:
    """使用履歴を取得"""
    logs = _load_json(USAGE_FILE, [])
    return logs[-limit:]


# ───────────────────────────────────────────────
# Cluster State（進化エンジンの判断基盤）
# ───────────────────────────────────────────────

def update_cluster_state(state_data: Dict):
    """クラスタ状態を更新"""
    _save_json(STATE_FILE, state_data)


def load_cluster_state() -> Dict:
    """クラスタ状態を読み込む"""
    return _load_json(STATE_FILE, {})


def update_mini_in_state(mini_id: str, mini_data: Dict):
    """クラスタ状態内のMini情報を更新"""
    state = load_cluster_state()
    if "minis" not in state:
        state["minis"] = {}
    state["minis"][mini_id] = mini_data
    update_cluster_state(state)


def get_mini_usage_rate(mini_id: str, time_window_seconds: int = 3600) -> float:
    """Miniの使用率を計算（直近N秒間）"""
    logs = get_usage_history(limit=10000)
    now = time.time()
    window_start = now - time_window_seconds
    
    # ログから該当Miniの使用回数をカウント
    usage_count = 0
    for log in logs:
        log_time = datetime.fromisoformat(log["timestamp"]).timestamp()
        if log_time >= window_start and log.get("mini_id") == mini_id:
            usage_count += 1
    
    # 全Miniの使用回数もカウント
    total_usage = 0
    for log in logs:
        log_time = datetime.fromisoformat(log["timestamp"]).timestamp()
        if log_time >= window_start and log.get("mini_id"):
            total_usage += 1
    
    if total_usage == 0:
        return 0.0
    
    return usage_count / total_usage

