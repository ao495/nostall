"""heartbeat.py - ポート/応答/CPU/メモリ監視"""

import psutil
import requests
import time
import json
import socket
from datetime import datetime
from pathlib import Path
from typing import List, Tuple, Dict, Any

from .adaptive import get_effective_thresholds

LOG_PATH = Path(__file__).parent / "nano_log.jsonl"
HEALTH_LOG_PATH = Path(__file__).parent.parent.parent.parent.parent / "logs" / "nano_health.jsonl"

# 監視閾値（ベースライン - 動的しきい値がない場合のデフォルト）
LATENCY_THRESHOLD_MS = 500
CPU_THRESHOLD_PERCENT = 90
MEMORY_THRESHOLD_PERCENT = 95

MICRO_CORE_URL = "http://127.0.0.1:8402"


def check_port(port: int) -> bool:
    """ポートがLISTEN中か確認"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def check_latency(url: str, timeout=3.0) -> float:
    """レスポンス遅延を測定"""
    try:
        start = time.time()
        resp = requests.get(url, timeout=timeout)
        if resp.status_code == 200:
            return round((time.time() - start) * 1000, 2)
        return -1
    except Exception:
        return -1


def check_mini_health(target_port: int, name: str = "unknown", url: str = None) -> Dict[str, Any]:
    """Miniの健康状態を包括的にチェック"""
    try:
        # ポートチェック
        port_ok = check_port(target_port)
        
        # HTTPヘルスチェック
        http_ok = False
        latency = None
        if url:
            try:
                start = time.time()
                resp = requests.get(url, timeout=2)
                latency = round((time.time() - start) * 1000, 2)
                http_ok = resp.status_code == 200
            except Exception:
                http_ok = False
                latency = -1
        
        # システムリソース監視
        cpu = psutil.cpu_percent(interval=0.1)
        mem = psutil.virtual_memory().percent
        
        # 総合判定
        ok = port_ok and http_ok and (latency is None or latency >= 0)
        
        # 動的しきい値を取得
        thr = get_effective_thresholds(name)
        
        status = {
            "mini": name,
            "port": target_port,
            "ok": ok,
            "port_ok": port_ok,
            "http_ok": http_ok,
            "latency_ms": latency,
            "cpu": cpu,
            "mem": mem,
            "latency_threshold": thr.latency_ms,
            "cpu_threshold": thr.cpu_percent,
            "memory_threshold": thr.memory_percent,
            "threshold_source": "adaptive" if thr.samples > 0 else "default",
            "timestamp": datetime.now().isoformat()
        }
        
        # 閾値チェック（異常検知）- 動的しきい値を使用
        anomaly_detected = False
        anomaly_reasons = []
        
        if not ok:
            anomaly_detected = True
            anomaly_reasons.append("service_down")
        
        if latency and latency > thr.latency_ms:
            anomaly_detected = True
            anomaly_reasons.append(f"high_latency_{latency}ms_threshold_{thr.latency_ms}ms")
        
        if cpu > thr.cpu_percent:
            anomaly_detected = True
            anomaly_reasons.append(f"high_cpu_{cpu}%_threshold_{thr.cpu_percent}%")
        
        if mem > thr.memory_percent:
            anomaly_detected = True
            anomaly_reasons.append(f"high_memory_{mem}%_threshold_{thr.memory_percent}%")
        
        if anomaly_detected:
            status["anomaly"] = True
            status["anomaly_reasons"] = anomaly_reasons
            # MicroCoreへ修復依頼を送信
            try:
                repair_payload = {
                    "mini": name,
                    "port": target_port,
                    "url": url,
                    "status": status,
                    "anomaly_reasons": anomaly_reasons
                }
                requests.post(
                    f"{MICRO_CORE_URL}/repair",
                    json=repair_payload,
                    timeout=5
                )
            except Exception:
                pass  # エラーは無視（ログに記録するだけ）
        
        # ヘルスログに記録
        HEALTH_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(HEALTH_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(status, ensure_ascii=False) + "\n")
        
        return status
    
    except Exception as e:
        return {
            "mini": name,
            "port": target_port,
            "ok": False,
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }


def heartbeat(targets: List[Tuple[str, str, int]]) -> List[Dict[str, Any]]:
    """複数Miniを監視"""
    results = []
    for name, url, port in targets:
        # 包括的ヘルスチェック
        status = check_mini_health(port, name, url)
        
        # 後方互換性のため、既存形式も保持
        entry = {
            "time": status.get("timestamp", datetime.now().isoformat()),
            "mini": name,
            "port": port,
            "alive": status.get("ok", False),
            "latency_ms": status.get("latency_ms", -1),
            "cpu": status.get("cpu", 0),
            "mem": status.get("mem", 0),
            "anomaly": status.get("anomaly", False)
        }
        results.append(entry)
        
        # 既存ログにも記録
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    
    return results

