"""
mini_reviewer_001.py
Reviewer Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
Reviewer 機能を提供します。
"""
import sys
import os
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
from typing import Optional, Dict, Any
import httpx


# FastAPI アプリの作成
app = FastAPI(
    title="Reviewer Mini Service",
    description="Reviewer Mini - レビュー専門MiniノードのAPI",
    version="1.0.0"
)


# リクエストモデル
class ReviewerRequest(BaseModel):
    """Reviewer リクエストモデル"""
    text: str
    operation: Optional[str] = "review"
    context: Optional[Dict[str, Any]] = None


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_HUB_URL", os.getenv("NOSTALL_URL", "http://127.0.0.1:8100"))
MINI_ID = os.getenv("MINI_ID", "mini_reviewer_001")
MINI_PORT = int(os.getenv("MINI_PORT", "8501"))
HUB_URL = "http://127.0.0.1:8100"


# ====== Heartbeat Loop ======
def heartbeat_loop(mini_id: str):
    """Hub に heartbeat を送信するループ"""
    while True:
        try:
            requests.post(f"{HUB_URL}/api/minis/heartbeat", json={"mini_id": mini_id}, timeout=3)
        except Exception as e:
            print(f"[Heartbeat ERROR] {e}")
        time.sleep(10)  # 10秒ごと


# ====== LLM Client ======
def get_llm_client():
    """LLMクライアントを取得"""
    try:
        from no_stall_ai.no_stall.llm_client import LLMClient
        return LLMClient()
    except Exception as e:
        print(f"[WARNING] Failed to import LLMClient: {e}")
        return None


# ====== API Endpoints ======
@app.get("/health")
async def health():
    """ヘルスチェック"""
    return HealthResponse(
        status="ok",
        service="reviewer_mini",
        version="1.0.0"
    )


@app.post("/review")
async def review(request: ReviewerRequest):
    """
    Reviewer エンドポイント
    
    入力テキストをレビューし、改善提案を返す
    """
    start_time = time.time()
    
    try:
        llm_client = get_llm_client()
        if not llm_client:
            raise HTTPException(status_code=500, detail="LLM client not available")
        
        # プロンプトを構築
        system_prompt = "あなたは厳密なレビュアーです。構文・ロジック・一貫性のエラーを指摘し、簡潔な改善提案を返してください。"
        
        user_prompt = f"""以下のテキストをレビューし、問題点と改善提案を簡潔に返してください。

テキスト:
{request.text}
"""
        
        # LLM呼び出し
        response = await llm_client.generate(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.2,
            max_tokens=512
        )
        
        latency_ms = int((time.time() - start_time) * 1000)
        
        # メトリクスを記録
        try:
            requests.post(
                f"{HUB_URL}/api/metrics/record",
                json={
                    "mini_id": MINI_ID,
                    "role": "reviewer",
                    "success": True,
                    "latency_ms": latency_ms,
                    "operation": request.operation
                },
                timeout=1
            )
        except Exception:
            pass  # メトリクス記録失敗は無視
        
        return {
            "result": response,
            "mini_id": MINI_ID,
            "role": "reviewer",
            "latency_ms": latency_ms
        }
        
    except Exception as e:
        latency_ms = int((time.time() - start_time) * 1000)
        
        # エラーメトリクスを記録
        try:
            requests.post(
                f"{HUB_URL}/api/metrics/record",
                json={
                    "mini_id": MINI_ID,
                    "role": "reviewer",
                    "success": False,
                    "latency_ms": latency_ms,
                    "error_type": str(type(e).__name__),
                    "operation": request.operation
                },
                timeout=1
            )
        except Exception:
            pass
        
        raise HTTPException(status_code=500, detail=str(e))


# ====== Startup Event ======
@app.on_event("startup")
async def startup_event():
    """起動時の処理"""
    print(f"[ReviewerMini] Starting {MINI_ID} on port {MINI_PORT}")
    print(f"[ReviewerMini] Hub URL: {HUB_URL}")
    
    # Heartbeatスレッドを開始
    heartbeat_thread = threading.Thread(target=heartbeat_loop, args=(MINI_ID,), daemon=True)
    heartbeat_thread.start()
    
    print(f"[ReviewerMini] {MINI_ID} started successfully")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=MINI_PORT)














