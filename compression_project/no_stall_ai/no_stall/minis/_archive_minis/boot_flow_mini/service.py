"""service.py - FastAPI起動API"""

from fastapi import FastAPI, Query
from .boot_core import start_all, restart_failed, get_status_all

app = FastAPI(title="BootFlowMini", version="0.1")


@app.get("/start")
def start_all_minis():
    """全Mini起動"""
    results = start_all()
    success_count = sum(1 for r in results if r.get("status") == "up")
    return {
        "status": "ok",
        "started": results,
        "success_count": success_count,
        "total_count": len(results)
    }


@app.get("/restart_failed")
def restart_failed_minis():
    """停止しているMiniを再起動"""
    results = restart_failed()
    success_count = sum(1 for r in results if r.get("status") == "up")
    return {
        "status": "ok",
        "restarted": results,
        "success_count": success_count,
        "total_count": len(results)
    }


@app.get("/status")
def status_all():
    """全Miniのステータスを取得"""
    results = get_status_all()
    up_count = sum(1 for r in results if r.get("status") == "up")
    return {
        "status": "ok",
        "minis": results,
        "up_count": up_count,
        "total_count": len(results)
    }

