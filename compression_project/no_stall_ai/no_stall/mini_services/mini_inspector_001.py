# no_stall_ai.no_stall.mini_services.mini_inspector_001.py
# StateInspector Mini - クラスタ状態診断専用Mini

from fastapi import FastAPI
from typing import Dict, Any, List
import os
import time
import requests
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

app = FastAPI(title="NoStall StateInspector Mini", version="1.0.0")

HUB_URL = os.getenv("HUB_URL", os.getenv("NOSTALL_URL", "http://127.0.0.1:8100"))
MINI_ID = os.getenv("MINI_ID", "mini_inspector_001")
MINI_PORT = int(os.getenv("MINI_PORT", "8315"))
ROLE = "inspector"
DEPTH = 0


def _handshake_with_hub() -> None:
    """Hubにhandshakeを送信"""
    payload = {
        "mini_id": MINI_ID,
        "role": ROLE,
        "depth": DEPTH,
        "module": "no_stall_ai.no_stall.mini_services.mini_inspector_001:app",
        "host": "127.0.0.1",
        "port": MINI_PORT,
        "metadata": {
            "category": "infra",
            "description": "Cluster state inspector",
            "abilities": ["inspect"]
        }
    }
    try:
        res = requests.post(f"{HUB_URL}/hub/handshake", json=payload, timeout=5)
        res.raise_for_status()
        print(f"[Inspector] Handshake success: {res.status_code}")
    except Exception as e:
        print(f"[Inspector] Handshake failed: {e}")


@app.on_event("startup")
def on_startup() -> None:
    """起動時の処理"""
    print("=" * 60)
    print("StateInspector Mini を起動します...")
    print(f"Mini ID : {MINI_ID}")
    print(f"Hub URL : {HUB_URL}")
    print(f"Port    : {MINI_PORT}")
    print("=" * 60)
    _handshake_with_hub()


def _fetch_minis() -> Dict[str, Any]:
    """Hub から minis 状態を取得 (/hub/minis/status を想定)"""
    try:
        res = requests.get(f"{HUB_URL}/hub/minis/status", timeout=5)
        res.raise_for_status()
        data = res.json()
        # 新しいHub形式: {mini_id: MiniInfo.dict()}
        return data
    except Exception as e:
        return {"_error": str(e)}


@app.get("/health")
def health() -> Dict[str, str]:
    """ヘルスチェック"""
    return {"status": "ok", "mini_id": MINI_ID, "role": ROLE}


@app.get("/inspect")
def inspect() -> Dict[str, Any]:
    """
    クラスタの状態を診断して返す。
    
    Returns
    -------
    Dict[str, Any]
        診断結果
        - status: "ok" | "degraded" | "error"
        - roles: ロール別カウント
        - clarify_depths: Clarify depth別カウント
        - stale_minis: ハートビートが古いMiniのリスト
        - errors: エラーリスト
        - warnings: 警告リスト
    """
    minis = _fetch_minis()
    
    if "_error" in minis:
        return {
            "status": "error",
            "error": f"hub_fetch_failed: {minis['_error']}",
            "roles": {},
            "clarify_depths": {0: 0, 1: 0, 3: 0},
            "stale_minis": [],
            "errors": ["hub_connection_failed"],
            "warnings": []
        }
    
    now = time.time()
    role_counts: Dict[str, int] = {}
    clarify_depth_counts: Dict[int, int] = {0: 0, 1: 0, 3: 0}
    stale_minis: List[str] = []
    
    # Mini情報を走査
    for mini_id, info in minis.items():
        if not isinstance(info, dict):
            continue
            
        role = info.get("role", "unknown")
        depth = info.get("depth")
        last_heartbeat = info.get("last_heartbeat", 0)
        
        # ロール別カウント
        role_counts[role] = role_counts.get(role, 0) + 1
        
        # Clarify depth別カウント
        if role == "clarify" and isinstance(depth, int):
            if depth in clarify_depth_counts:
                clarify_depth_counts[depth] += 1
        
        # ハートビートチェック（60秒以上古いものはstale扱い）
        if last_heartbeat:
            try:
                heartbeat_age = now - float(last_heartbeat)
                if heartbeat_age > 60.0:
                    stale_minis.append(mini_id)
            except (ValueError, TypeError):
                # last_heartbeatが無効な値の場合はスキップ
                pass
    
    errors: List[str] = []
    warnings: List[str] = []
    
    # ロール必須チェック
    if role_counts.get("commit", 0) == 0:
        errors.append("no_commit_minis")
    if role_counts.get("clarify", 0) == 0:
        errors.append("no_clarify_minis")
    
    # Clarify 深度チェック
    if clarify_depth_counts[0] == 0:
        warnings.append("no_clarify_depth0 (fast layer missing)")
    if clarify_depth_counts[1] == 0:
        warnings.append("no_clarify_depth1 (reasoning layer missing)")
    if clarify_depth_counts[3] == 0:
        warnings.append("no_clarify_depth3 (structural layer missing)")
    
    # Stale minis警告
    if stale_minis:
        warnings.append(f"stale_minis_detected ({len(stale_minis)} minis)")
    
    # 全体ステータス決定
    overall = "ok"
    if errors:
        overall = "error"
    elif warnings:
        overall = "degraded"
    
    return {
        "status": overall,
        "roles": role_counts,
        "clarify_depths": clarify_depth_counts,
        "stale_minis": stale_minis,
        "errors": errors,
        "warnings": warnings,
        "total_minis": len(minis),
        "inspected_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
    }


@app.get("/")
def root() -> Dict[str, Any]:
    """ルートエンドポイント"""
    return {
        "service": "NoStall StateInspector Mini",
        "mini_id": MINI_ID,
        "role": ROLE,
        "endpoints": {
            "health": "/health",
            "inspect": "/inspect"
        }
    }


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("StateInspector Mini を起動します...")
    print(f"Mini ID: {MINI_ID}")
    print(f"Hub URL: {HUB_URL}")
    print(f"Port: {MINI_PORT}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )














