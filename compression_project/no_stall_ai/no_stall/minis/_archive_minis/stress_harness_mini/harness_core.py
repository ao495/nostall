"""harness_core.py - ログ集計・分析・耐久スコア算出"""

import json
import statistics
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Tuple, List

NANO_LOG = Path(__file__).parent.parent / "nano_core" / "nano_log.jsonl"
MICRO_LOG = Path(__file__).parent.parent / "micro_core" / "micro_log.jsonl"


def load_logs() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Nano/Micro両方のログを読み込む"""
    nano, micro = [], []
    
    if NANO_LOG.exists():
        try:
            content = NANO_LOG.read_text(encoding="utf-8")
            nano = [json.loads(l) for l in content.splitlines() if l.strip()]
        except Exception as e:
            print(f"[StressHarness] Nanoログ読み込みエラー: {e}")
    
    if MICRO_LOG.exists():
        try:
            content = MICRO_LOG.read_text(encoding="utf-8")
            micro = [json.loads(l) for l in content.splitlines() if l.strip()]
        except Exception as e:
            print(f"[StressHarness] Microログ読み込みエラー: {e}")
    
    return nano, micro


def summarize_logs() -> Dict[str, Any]:
    """ログを集計して耐久性指標を算出"""
    nano, micro = load_logs()
    
    if not nano:
        return {"status": "no_data", "message": "Nanoログが存在しません"}
    
    # レイテンシー統計
    latencies = [n["latency_ms"] for n in nano if n.get("latency_ms", -1) > 0]
    avg_latency = round(statistics.mean(latencies), 2) if latencies else None
    max_latency = round(max(latencies), 2) if latencies else None
    min_latency = round(min(latencies), 2) if latencies else None
    median_latency = round(statistics.median(latencies), 2) if latencies else None
    
    # アップタイム計算
    alive_count = sum(1 for n in nano if n.get("alive", False))
    uptime = (alive_count / len(nano) * 100) if nano else 0
    
    # 修復・再起動統計
    repair_count = len(micro)
    restart_count = sum(1 for m in micro if m.get("action") == "restart")
    
    # CPU使用率統計
    cpu_values = [n.get("cpu", 0) for n in nano if n.get("cpu") is not None]
    avg_cpu = round(statistics.mean(cpu_values), 2) if cpu_values else None
    max_cpu = round(max(cpu_values), 2) if cpu_values else None
    
    # 耐久スコア算出（0-100）
    # アップタイム60% + レイテンシー40% - 再起動ペナルティ
    latency_score = 0
    if avg_latency:
        # レイテンシーが低いほど高スコア（100ms以下で満点）
        latency_score = max(0, 100 - (avg_latency / 10))
    
    base_score = (uptime * 0.6) + (latency_score * 0.4)
    # 再起動1回につき5ポイント減点
    durability_score = max(0, min(100, round(base_score - (restart_count * 5), 2)))
    
    # 時間範囲
    if nano:
        first_time = nano[0].get("time", "")
        last_time = nano[-1].get("time", "")
    else:
        first_time = ""
        last_time = ""
    
    return {
        "status": "ok",
        "uptime_percent": round(uptime, 2),
        "avg_latency_ms": avg_latency,
        "max_latency_ms": max_latency,
        "min_latency_ms": min_latency,
        "median_latency_ms": median_latency,
        "avg_cpu_percent": avg_cpu,
        "max_cpu_percent": max_cpu,
        "repair_count": repair_count,
        "restart_count": restart_count,
        "durability_score": durability_score,
        "sample_size": len(nano),
        "first_record": first_time,
        "last_record": last_time,
        "last_update": datetime.now().isoformat(),
    }

