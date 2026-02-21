"""service.py - FastAPI + retry/recover loop"""

from fastapi import FastAPI, Query, Body
from typing import Optional, Dict, Any
from .recover import retry_request, restart_service

app = FastAPI(title="MicroCore", version="0.1")


@app.get("/repair")
def repair_get(url: str = Query(...), port: int = Query(...)):
    """修復（GET版 - 後方互換性のため保持）"""
    ok = retry_request(url)
    if not ok:
        result = restart_service(port)
        return {"status": "restarted", "port": port, "result": result}
    return {"status": "ok", "port": port}


@app.post("/repair")
def repair_post(repair_data: Dict[str, Any] = Body(...)):
    """
    修復（POST版 - NanoCoreからの通知用）
    
    Parameters
    ----------
    repair_data : Dict[str, Any]
        {
            "mini": str,
            "port": int,
            "url": str (optional),
            "status": dict (optional),
            "anomaly_reasons": list (optional)
        }
    """
    mini_name = repair_data.get("mini", "unknown")
    port = repair_data.get("port")
    url = repair_data.get("url")
    anomaly_reasons = repair_data.get("anomaly_reasons", [])
    
    if not port:
        return {"status": "error", "message": "port is required"}
    
    # まず再試行を試みる
    if url:
        ok = retry_request(url, max_retry=2)
        if ok:
            return {
                "status": "ok",
                "port": port,
                "mini": mini_name,
                "action": "retry_success"
            }
    
    # 再試行が失敗したら再起動
    result = restart_service(port, mini_name, url)
    
    return {
        "status": "restarted" if result.get("started") else "restart_failed",
        "port": port,
        "mini": mini_name,
        "anomaly_reasons": anomaly_reasons,
        "result": result
    }

