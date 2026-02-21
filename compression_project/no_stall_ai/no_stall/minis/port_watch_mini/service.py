from __future__ import annotations

from typing import List, Optional, Dict, Any

from fastapi import FastAPI, Query
from pydantic import BaseModel

from .port_watch_core import PortWatchCore


app = FastAPI(
    title="PortWatchMini",
    version="1.0.0",
)

_core = PortWatchCore()


class ScanRequest(BaseModel):
    ports: Optional[List[int]] = None
    dry_run: bool = False


@app.get("/health")
def health() -> Dict[str, Any]:
    return {"status": "ok", "mini": "port_watch_mini"}


@app.get("/ports/list")
def ports_list(
    ports: Optional[str] = Query(
        default=None,
        description="カンマ区切りのポート番号（例: 8100,8200,8412）",
    )
) -> Dict[str, Any]:
    target_ports: Optional[List[int]] = None
    if ports:
        target_ports = [int(p.strip()) for p in ports.split(",") if p.strip()]

    data = _core.list_ports(ports=target_ports, only_listen=True)
    return {"status": "ok", "ports": data}


@app.post("/ports/scan_and_clean")
def ports_scan_and_clean(req: ScanRequest) -> Dict[str, Any]:
    result = _core.scan_and_clean(
        ports=req.ports,
        dry_run=req.dry_run,
    )
    return {"status": "ok", "result": result}


@app.post("/ports/kill")
def ports_kill(req: ScanRequest) -> Dict[str, Any]:
    if not req.ports:
        return {
            "status": "error",
            "message": "ports を少なくとも 1 つ指定してください。",
        }

    result = _core.kill_by_ports(
        ports=req.ports,
        dry_run=req.dry_run,
    )
    return {"status": "ok", "result": result}


@app.post("/ports/cleanup_fin_wait")
def ports_cleanup_fin_wait(req: ScanRequest) -> Dict[str, Any]:
    """
    FIN_WAIT_2 / CLOSE_WAIT 状態を自動クリーンアップ（v2.1 新機能）。
    
    Windows の決め技:
    1. CLOSE_WAIT を先に kill
    2. FIN_WAIT_2 の残骸をチェック
    3. TIME_WAIT の PID が 0 → 解放待ち
    4. 再試行してポートを即起動
    """
    result = _core.cleanup_fin_wait_states(
        ports=req.ports,
        dry_run=req.dry_run,
        auto_retry=True,
    )
    return {"status": "ok", "result": result}


def run(host: str = "127.0.0.1", port: int = 8490) -> None:
    """
    uvicorn から呼ぶ用:
    uvicorn no_stall.minis.port_watch_mini.service:app --host 127.0.0.1 --port 8490
    """
    import uvicorn

    uvicorn.run("no_stall.minis.port_watch_mini.service:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    run()






