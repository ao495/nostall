"""service.py - FastAPI + heartbeat loop"""

from fastapi import FastAPI, Query
from threading import Thread
import time
import requests
import logging
from .heartbeat import heartbeat
from .adaptive import recompute_from_log, load_adaptive_thresholds

app = FastAPI(title="NanoCore", version="0.1")

# MicroCoreのURL（自動修復用）
MICRO_CORE_URL = "http://127.0.0.1:8402"

TARGETS = [
    ("ClarifyMini", "http://127.0.0.1:8301/health", 8301),
    ("FluxMini", "http://127.0.0.1:8302/health", 8302),
    ("ExecutionMini", "http://127.0.0.1:8409/statistics", 8409),
]

latest = []

logger = logging.getLogger("nano_core")
if not logger.handlers:
    logger.setLevel(logging.INFO)


def trigger_repair(url: str, port: int):
    """異常検知時にMicroCoreの/repairを呼び出す"""
    try:
        repair_url = f"{MICRO_CORE_URL}/repair?url={url}&port={port}"
        logger.info(f"[NanoCore] 異常検知: {url} (port:{port}) → MicroCore修復をトリガー")
        response = requests.get(repair_url, timeout=5)
        if response.status_code == 200:
            result = response.json()
            logger.info(f"[NanoCore] 修復結果: {result}")
            return result
        else:
            logger.warning(f"[NanoCore] 修復リクエスト失敗: {response.status_code}")
            return None
    except Exception as e:
        logger.error(f"[NanoCore] 修復トリガーエラー: {e}")
        return None


def loop():
    global latest
    while True:
        latest = heartbeat(TARGETS)
        
        # 異常検知時にMicroCoreを自動呼び出し
        for result in latest:
            if not result.get("alive", True) or result.get("latency_ms", 0) == -1:
                mini_name = result.get("mini", "")
                port = result.get("port", 0)
                # TARGETSから対応するURLを取得
                url = None
                for name, target_url, target_port in TARGETS:
                    if name == mini_name and target_port == port:
                        url = target_url
                        break
                
                if url:
                    trigger_repair(url, port)
        
        time.sleep(5)


@app.on_event("startup")
def start_loop():
    Thread(target=loop, daemon=True).start()


@app.get("/status")
def get_status():
    return {"results": latest}


@app.get("/adaptive/status")
def adaptive_status():
    """現在の動的しきい値と元になったサンプル数を返す"""
    thresholds = load_adaptive_thresholds()
    return {
        "status": "ok",
        "thresholds": {
            mini: {
                "latency_ms": th.latency_ms,
                "cpu_percent": th.cpu_percent,
                "memory_percent": th.memory_percent,
                "samples": th.samples,
                "updated_at": th.updated_at,
            }
            for mini, th in thresholds.items()
        }
    }


@app.post("/adaptive/recalc")
def adaptive_recalc(window: int = Query(500, ge=50, le=5000)):
    """nano_health.jsonl の最近 window 件から動的しきい値を再計算"""
    thresholds = recompute_from_log(window=window)
    return {
        "status": "ok",
        "window": window,
        "thresholds": {
            mini: {
                "latency_ms": th.latency_ms,
                "cpu_percent": th.cpu_percent,
                "memory_percent": th.memory_percent,
                "samples": th.samples,
                "updated_at": th.updated_at,
            }
            for mini, th in thresholds.items()
        }
    }

