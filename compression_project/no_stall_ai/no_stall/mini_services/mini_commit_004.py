"""
mini_commit_004.py
Commit Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
Commit 機能を提供します。
"""
import sys
import os
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import httpx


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


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_URL", "http://127.0.0.1:8100")
MINI_ID = os.getenv("MINI_ID", "mini_commit_004")
MINI_PORT = int(os.getenv("MINI_PORT", "8014"))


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
        "service": "mini_commit_004",
        "version": "1.0.0"
    }


@app.post("/commit")
async def commit(request: CommitRequest) -> Dict[str, Any]:
    """
    Commit エンドポイント
    
    テキストを受け取り、commit処理を行います。
    
    Parameters
    ----------
    request : CommitRequest
        Commit リクエスト（text, operation）
    
    Returns
    -------
    Dict[str, Any]
        Commit 結果
        - status: "ok" | "error"
        - result: str (処理結果)
        - meta: dict (メタ情報)
    """
    try:
        result = commit_text(
            text=request.text,
            operation=request.operation or "summarize"
        )
        
        return {
            "status": "ok",
            **result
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
    Mini 起動時に NoStall に対してハンドシェイクを送信
    """
    # 自分のエンドポイントURLを構築
    mini_base_url = f"http://127.0.0.1:{MINI_PORT}"
    
    payload = {
        "mini_id": MINI_ID,
        "model": "gpt-5-mini",
        "abilities": ["commit"],
        "version": "1.0.0",
        "heartbeat": 10,
        "endpoints": {
            "commit": f"{mini_base_url}/commit",
            "health": f"{mini_base_url}/health"
        }
    }
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{NO_STALL_BASE_URL}/api/minis/handshake",
                json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            
            # ログに role や heartbeat_interval を出力
            print(f"[Mini Handshake] registered: mini_id={MINI_ID}, role={data.get('assigned_role')}, heartbeat_interval={data.get('heartbeat_interval')}")
            if data.get("router_rules"):
                print(f"[Mini Handshake] router_rules: {data.get('router_rules')}")
    
    except Exception as e:
        print(f"[Mini Handshake] failed: {e}")
        # ハンドシェイク失敗は警告のみ（Mini は起動を続行）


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
