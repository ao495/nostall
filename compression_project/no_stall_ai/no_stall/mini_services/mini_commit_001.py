"""
mini_commit_001.py
Commit Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
Commit 機能を提供します。
"""
import sys
import os
import json
import threading
import time
import requests
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import httpx

# Auto Depth Loop: 共通ユーティリティ
try:
    from no_stall_ai.no_stall.mini_services.utils import is_stable_answers
except ImportError:
    # フォールバック: 直接定義
    def is_stable_answers(history: List[str]) -> bool:
        """直近2つの回答が「ほぼ同じ」なら安定とみなす"""
        if len(history) < 2:
            return False
        a = history[-1].strip()
        b = history[-2].strip()
        if not a or not b:
            return False
        if a == b:
            return True
        la, lb = len(a), len(b)
        if la == 0 or lb == 0:
            return False
        diff = abs(la - lb) / max(la, lb)
        return diff < 0.05  # 5%未満


# FastAPI アプリの作成
app = FastAPI(
    title="Commit Mini Service",
    description="Commit Mini - Commit専門MiniノードのAPI",
    version="1.0.0"
)


# リクエストモデル
class CommitRequest(BaseModel):
    """Commit リクエストモデル"""
    text: str
    operation: Optional[str] = "summarize"
    instruction: Optional[str] = None  # どう直すか
    context: Optional[Dict[str, Any]] = None
    options: Optional[Dict[str, Any]] = None  # Auto Depth Loop: depthを含む


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_HUB_URL", os.getenv("NOSTALL_URL", "http://127.0.0.1:8100"))
MINI_ID = os.getenv("MINI_ID", "mini_commit_001")
MINI_PORT = int(os.getenv("MINI_PORT", "8011"))
HUB_URL = "http://127.0.0.1:8100"


# ====== Heartbeat Loop ======
def heartbeat_loop(mini_id: str):
    """Hub に heartbeat を送信するループ（新しいHub対応）"""
    while True:
        try:
            # 新しいHubのエンドポイントを試す
            requests.post(f"{HUB_URL}/hub/heartbeat", json={"mini_id": mini_id}, timeout=3)
        except Exception:
            # フォールバック: 旧Hub APIを試す
            try:
                requests.post(f"{HUB_URL}/api/minis/heartbeat", json={"mini_id": mini_id}, timeout=3)
            except Exception as e:
                print(f"[Heartbeat ERROR] {e}")
        time.sleep(10)  # 10秒ごと


# MiniBoot削除: Hubは外部で起動される前提（Clarify Miniと同じ安全な設計）


def commit_text(text: str, operation: str = "summarize") -> Dict[str, Any]:
    """
    テキストをcommit処理する（簡易実装）
    
    Parameters
    ----------
    text : str
        入力テキスト
    operation : str
        操作名
    
    Returns
    -------
    Dict[str, Any]
        Commit 結果
        - result: str (処理結果)
        - meta: dict (メタ情報)
    """
    # 簡易実装: 基本的な処理
    # 実際の実装では、LLM API呼び出しなどを実装
    
    result_text = text.strip()
    
    # 簡易処理（実際にはLLM APIを呼び出す）
    if operation == "summarize":
        # 要約の簡易実装
        lines = result_text.split('\n')
        if len(lines) > 3:
            result_text = '\n'.join(lines[:3]) + "\n..."
    
    return {
        "result": result_text,
        "meta": {
            "operation": operation,
            "length": len(result_text),
            "mini_id": MINI_ID
        }
    }


# ====== エンドポイント ======

@app.get("/health", response_model=HealthResponse)
async def health():
    """
    Health Check エンドポイント
    
    Returns
    -------
    HealthResponse
        ヘルスチェック結果
    """
    return {
        "status": "ok",
        "service": "mini_commit_001",
        "version": "1.0.0"
    }


@app.post("/commit")
async def commit(request: CommitRequest) -> Dict[str, Any]:
    """
    Commit エンドポイント（Auto Depth Loop対応）
    
    テキストを受け取り、commit処理を行います。
    深度ループで修正案の多段評価を実行します。
    
    Parameters
    ----------
    request : CommitRequest
        Commit リクエスト（text, operation, instruction, options）
    
    Returns
    -------
    Dict[str, Any]
        Commit 結果
        - status: "ok" | "error"
        - result: str (処理結果)
        - used_depth: int (実際に使用した深度)
        - max_depth: int (最大深度)
        - history: List[str] (深度ループの履歴)
        - reasoning: Optional[str] (推論過程)
        - meta: dict (メタ情報)
    """
    try:
        # Auto Depth Loop: depthをoptionsから読み取る
        options = request.options or {}
        depth = options.get("depth") or 2
        try:
            depth = int(depth)
        except Exception:
            depth = 2
        depth = max(1, min(16, depth))
        
        # 深度ループ: 修正案の多段評価
        patches: List[str] = []
        last_reasoning: Optional[str] = None
        
        # ログ出力用（簡易版）
        import logging
        logger = logging.getLogger("commit_mini")
        
        logger.info(f"[CommitMini] Starting depth loop: max_depth={depth}, text_len={len(request.text)}")
        
        for i in range(depth):
            logger.info(f"[CommitMini] step={i + 1}/{depth}")
            # 既存のCommit処理を実行
            result = commit_text(
                text=request.text,
                operation=request.operation or "summarize"
            )
            
            patch_text = result.get("result", "")
            reasoning = result.get("reasoning")
            
            patches.append(patch_text)
            last_reasoning = reasoning
            
            # 安定してきたら早期打ち切り
            if is_stable_answers(patches):
                logger.info(f"[CommitMini] Early stop at step {i + 1} (stable patches)")
                break
        
        final_patch = patches[-1] if patches else request.text
        used_depth = len(patches)
        logger.info(f"[CommitMini] Completed: used_depth={used_depth}/{depth}")
        
        return {
            "status": "ok",
            "result": final_patch,
            "used_depth": len(patches),
            "max_depth": depth,
            "history": patches,
            "reasoning": last_reasoning,
            "meta": {
                "operation": request.operation or "summarize",
                "length": len(final_patch),
                "mini_id": MINI_ID
            }
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Commit処理中にエラーが発生しました: {str(e)}"
        )


@app.get("/")
async def root():
    """
    ルートエンドポイント
    
    Returns
    -------
    Dict[str, str]
        サービス情報
    """
    return {
        "service": "Commit Mini Service",
        "version": "1.0.0",
        "mini_id": MINI_ID,
        "endpoints": {
            "health": "/health",
            "commit": "/commit (POST)"
        }
    }


# ====== 起動時ハンドシェイク ======
@app.on_event("startup")
async def startup_handshake():
    """
    Mini 起動時に NoStall Hub に対してハンドシェイクを送信
    MiniBoot削除: Hubは外部で起動される前提（Clarify Miniと同じ安全な設計）
    """
    mini_base_url = f"http://127.0.0.1:{MINI_PORT}"
    
    # profile.jsonからroleとdepth情報を読み込む
    role = "commit"  # デフォルト
    depth = None
    try:
        base_dir = Path(__file__).resolve().parents[3]  # compression_project
        profile_path = base_dir / "no_stall_ai" / "no_stall" / "minis" / MINI_ID / "profile.json"
        if profile_path.exists():
            with open(profile_path, "r", encoding="utf-8") as f:
                profile = json.load(f)
                role = profile.get("role", "commit")
                depth = profile.get("depth")
                print(f"[Handshake] Loaded role={role}, depth={depth} from profile.json")
    except Exception as e:
        print(f"[Handshake] Failed to load profile.json: {e}")
    
    # 新しいHub形式のhandshake
    payload = {
        "mini_id": MINI_ID,
        "role": role,
        "depth": depth,
        "module": "no_stall_ai.no_stall.mini_services.mini_commit_001:app",
        "host": "127.0.0.1",
        "port": MINI_PORT,
        "metadata": {
            "abilities": ["commit"],
            "endpoints": {
                "commit": f"{mini_base_url}/commit",
                "health": f"{mini_base_url}/health"
            }
        }
    }
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # 新しいHubのエンドポイントを試す
            resp = await client.post(
                f"{NO_STALL_BASE_URL}/hub/handshake",
                json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            print(f"[Mini Handshake] registered: mini_id={MINI_ID}, role={role}, depth={depth}")
    except Exception as e:
        # フォールバック: 旧Hub APIを試す
        try:
            old_payload = {
                "mini_id": MINI_ID,
                "model": "gpt-5-mini",
                "abilities": ["commit"],
                "version": "1.0.0",
                "heartbeat": 10,
                "depth": depth,
                "endpoints": {
                    "commit": f"{mini_base_url}/commit",
                    "health": f"{mini_base_url}/health"
                }
            }
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{NO_STALL_BASE_URL}/api/minis/handshake",
                    json=old_payload
                )
                resp.raise_for_status()
                data = resp.json()
                print(f"[Mini Handshake] registered (old API): mini_id={MINI_ID}, role={data.get('assigned_role')}")
        except Exception as e2:
            print(f"[Mini Handshake] failed: {e2}")
            # ハンドシェイク失敗は警告のみ（Mini は起動を続行）
    
    # Heartbeat loop を開始
    threading.Thread(target=heartbeat_loop, args=(MINI_ID,), daemon=True).start()
    print(f"[Heartbeat] Started heartbeat loop for {MINI_ID}")


# ====== 起動テスト用 ======
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Commit Mini Service を起動します...")
    print(f"Mini ID: {MINI_ID}")
    print(f"NoStall URL: {NO_STALL_BASE_URL}")
    print(f"Port: {MINI_PORT}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )
