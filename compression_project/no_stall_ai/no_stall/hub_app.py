# hub_app.py — NoStall Hub (Central Registry + Mini Directory)
# 最新構成対応版（Clarify/Commit/Reviewer/Optimizer + depth + routing）

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn
from typing import Dict, Optional
import time
import uuid

app = FastAPI(title="NoStall Hub", version="2.0")

# =====================================================================
# 内部レジストリ（Mini一覧）
# =====================================================================

class MiniInfo(BaseModel):
    mini_id: str
    role: str
    depth: Optional[int] = None
    module: str
    host: str
    port: int
    last_heartbeat: float
    metadata: Dict = {}

# mini_id → MiniInfo
MINI_REGISTRY: Dict[str, MiniInfo] = {}



# =====================================================================
# Handshake（Mini起動時にHubへ自己登録）
# =====================================================================

class HandshakeRequest(BaseModel):
    mini_id: str
    role: str
    depth: Optional[int] = None
    module: str
    host: str
    port: int
    metadata: Optional[Dict] = {}

@app.post("/hub/handshake")
def register_mini(req: HandshakeRequest):
    MINI_REGISTRY[req.mini_id] = MiniInfo(
        mini_id=req.mini_id,
        role=req.role,
        depth=req.depth,
        module=req.module,
        host=req.host,
        port=req.port,
        last_heartbeat=time.time(),
        metadata=req.metadata or {}
    )
    return {"status": "ok", "registered": req.mini_id}



# =====================================================================
# Miniステータス確認
# =====================================================================

@app.get("/hub/minis/list")
def list_minis():
    return {"status": "ok", "count": len(MINI_REGISTRY), "minis": list(MINI_REGISTRY.values())}

@app.get("/hub/minis/status")
def status_minis():
    return {mini_id: info.dict() for mini_id, info in MINI_REGISTRY.items()}



# =====================================================================
# Heartbeat（Mini → Hub）
# =====================================================================

class HeartbeatRequest(BaseModel):
    mini_id: str
    load: float = 0.0
    metadata: Optional[Dict] = {}

@app.post("/hub/heartbeat")
def heartbeat(req: HeartbeatRequest):
    if req.mini_id not in MINI_REGISTRY:
        raise HTTPException(404, "Mini not registered")

    MINI_REGISTRY[req.mini_id].last_heartbeat = time.time()
    MINI_REGISTRY[req.mini_id].metadata.update(req.metadata or {})

    return {"status": "alive", "mini_id": req.mini_id}



# =====================================================================
# Mini削除（淘汰後）
# =====================================================================

@app.delete("/hub/minis/{mini_id}")
def delete_mini(mini_id: str):
    if mini_id in MINI_REGISTRY:
        del MINI_REGISTRY[mini_id]
        return {"status": "deleted", "mini_id": mini_id}
    raise HTTPException(404, "Mini not found")



# =====================================================================
# Routing（Commander用：role & depthでMini候補取得）
# =====================================================================

@app.get("/hub/select")
def select_mini(role: str, depth: Optional[int] = None):
    candidates = []

    for mini in MINI_REGISTRY.values():
        if mini.role != role:
            continue
        if depth is not None and mini.depth != depth:
            continue
        candidates.append(mini)

    if not candidates:
        return {"status": "no_candidate", "role": role, "depth": depth}

    # とりあえずランダムではなく最初のを返す（Commander側が重み選択を実施）
    selected = candidates[0]
    return {
        "status": "ok",
        "mini": selected.dict()
    }


@app.get("/hub/select_multi")
def select_minis_multi(role: str, depth: Optional[int] = None, limit: int = 3):
    """
    複数のMini候補を返す（協力推論用）
    
    Parameters
    ----------
    role : str
        ロール名
    depth : Optional[int]
        深度（オプション）
    limit : int
        返す候補数の上限（デフォルト: 3）
    
    Returns
    -------
    Dict
        {
            "status": "ok",
            "candidates": [MiniInfo, ...],
            "count": int
        }
    """
    candidates = []

    for mini in MINI_REGISTRY.values():
        if mini.role != role:
            continue
        if depth is not None and mini.depth != depth:
            continue
        candidates.append(mini)

    if not candidates:
        return {"status": "no_candidate", "role": role, "depth": depth, "count": 0}

    # 上限まで返す（現在は全て返すが、将来的にはスコアでソート可能）
    result_candidates = candidates[:limit]
    
    return {
        "status": "ok",
        "candidates": [mini.dict() for mini in result_candidates],
        "count": len(result_candidates)
    }



# =====================================================================
# Hub起動
# =====================================================================

def start():
    uvicorn.run("no_stall_ai.no_stall.hub_app:app",
                host="127.0.0.1",
                port=8100,
                reload=False)

if __name__ == "__main__":
    start()












