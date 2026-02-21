# no_stall_ai/no_stall/shadow_commander.py
"""
Shadow Commander
影の司令塔 + バッファ + 監視役
Commanderが生きている時はプロキシ、死んでいる時はキューに保存
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# ------------------------------------------------------
# 設定
# ------------------------------------------------------

COMMANDER_URL = "http://127.0.0.1:8200"
HUB_URL = "http://127.0.0.1:8100"

BASE_DIR = Path(__file__).resolve().parents[3] / ".nostall" / "shadow"  # compression_project/.nostall/shadow
QUEUE_PATH = BASE_DIR / "queue.jsonl"

BASE_DIR.mkdir(parents=True, exist_ok=True)


# ------------------------------------------------------
# モデル
# ------------------------------------------------------

class ShadowRunRequest(BaseModel):
    text: str
    operation: str
    options: Optional[Dict[str, Any]] = None


class ShadowRunResponse(BaseModel):
    mode: str  # "proxy" or "buffer"
    commander_up: bool
    status: str  # "ok" / "queued" / "error"
    request_id: Optional[str] = None
    commander_result: Optional[Dict[str, Any]] = None
    message: Optional[str] = None


# ------------------------------------------------------
# ユーティリティ
# ------------------------------------------------------

def now_ts() -> float:
    """現在時刻のタイムスタンプ"""
    return time.time()


def check_commander_health(timeout: float = 0.8) -> bool:
    """Commanderのヘルスチェック"""
    try:
        r = requests.get(f"{COMMANDER_URL}/health", timeout=timeout)
        return r.status_code == 200
    except Exception:
        return False


def check_hub_health(timeout: float = 0.8) -> bool:
    """Hubのヘルスチェック"""
    try:
        r = requests.get(f"{HUB_URL}/health", timeout=timeout)
        return r.status_code == 200
    except Exception:
        return False


def iter_queue() -> List[Dict[str, Any]]:
    """キューから全エントリを読み込む"""
    if not QUEUE_PATH.exists():
        return []
    
    items: List[Dict[str, Any]] = []
    with QUEUE_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                # 壊れた行はスキップ
                continue
    return items


def write_queue(items: List[Dict[str, Any]]) -> None:
    """キュー全体を書き込む"""
    with QUEUE_PATH.open("w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")


def append_queue(entry: Dict[str, Any]) -> None:
    """キューにエントリを追加"""
    with QUEUE_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


# ------------------------------------------------------
# FastAPI アプリ
# ------------------------------------------------------

app = FastAPI(title="NoStall Shadow Commander", version="0.1.0")


@app.get("/health")
def shadow_health() -> Dict[str, Any]:
    """Shadow Commander自身のヘルスチェック"""
    commander_up = check_commander_health()
    hub_up = check_hub_health()
    mode = "proxy" if commander_up else "buffer"
    
    queued = 0
    for item in iter_queue():
        if item.get("status") == "queued":
            queued += 1
    
    return {
        "status": "ok",
        "mode": mode,
        "commander_up": commander_up,
        "hub_up": hub_up,
        "queued": queued,
        "ts": now_ts(),
    }


@app.post("/shadow/run", response_model=ShadowRunResponse)
def shadow_run(payload: ShadowRunRequest) -> ShadowRunResponse:
    """メイン窓口：Commanderが生きていればプロキシ、死んでいればキューに保存"""
    commander_up = check_commander_health()
    
    # Commander が生きていればプロキシ
    if commander_up:
        try:
            r = requests.post(
                f"{COMMANDER_URL}/commander/run",
                json={
                    "text": payload.text,
                    "operation": payload.operation,
                    "options": payload.options or {},
                    "source": "shadow_proxy",
                },
                timeout=60,
            )
            r.raise_for_status()
            data = r.json()
            return ShadowRunResponse(
                mode="proxy",
                commander_up=True,
                status="ok",
                commander_result=data,
            )
        except Exception as e:
            # ここで落ちたらバッファモードに切り替え
            commander_up = False
    
    # Commander がダウンしている or プロキシ失敗 → キューに積む
    req_id = str(uuid.uuid4())
    entry = {
        "id": req_id,
        "ts": now_ts(),
        "status": "queued",
        "payload": {
            "text": payload.text,
            "operation": payload.operation,
            "options": payload.options or {},
        },
    }
    append_queue(entry)
    
    return ShadowRunResponse(
        mode="buffer",
        commander_up=False,
        status="queued",
        request_id=req_id,
        message="Commander is down; request has been queued by Shadow Commander.",
    )


@app.get("/shadow/queue")
def shadow_queue() -> Dict[str, Any]:
    """キューの中身を確認"""
    items = iter_queue()
    return {
        "count": len(items),
        "queued": [i for i in items if i.get("status") == "queued"],
        "synced": [i for i in items if i.get("status") == "synced"],
    }


@app.post("/shadow/sync")
def shadow_sync(max_items: int = 20) -> Dict[str, Any]:
    """Commander復活後に差分を流し込む用の手動エンドポイント"""
    if not check_commander_health():
        raise HTTPException(status_code=503, detail="Commander not available")
    
    items = iter_queue()
    processed = 0
    updated: List[Dict[str, Any]] = []
    results: List[Dict[str, Any]] = []
    
    for item in items:
        if item.get("status") != "queued":
            updated.append(item)
            continue
        
        if processed >= max_items:
            updated.append(item)
            continue
        
        payload = item.get("payload") or {}
        try:
            r = requests.post(
                f"{COMMANDER_URL}/commander/run",
                json={
                    "text": payload.get("text", ""),
                    "operation": payload.get("operation", ""),
                    "options": payload.get("options", {}),
                    "source": "shadow_sync",
                },
                timeout=60,
            )
            r.raise_for_status()
            result = r.json()
            item["status"] = "synced"
            item["synced_ts"] = now_ts()
            item["result"] = result
            results.append({
                "id": item.get("id"),
                "ok": True,
            })
        except Exception as e:
            # 失敗したらそのまま queued のまま残す
            item["last_error"] = str(e)
            results.append({
                "id": item.get("id"),
                "ok": False,
                "error": str(e),
            })
        
        updated.append(item)
        processed += 1
    
    write_queue(updated)
    
    return {
        "status": "ok",
        "processed": processed,
        "results": results,
    }













