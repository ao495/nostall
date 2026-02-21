"""
shadow_run_mini/service.py
ShadowRunMini Service - FastAPI アプリケーション

影の実行で影響を検証するMini
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging

from .shadow_run_core import compare_behaviors, batch_compare

logger = logging.getLogger("shadow_run_mini")

app = FastAPI(
    title="ShadowRun Mini Service",
    description="ShadowRun Mini - 影の実行で影響を検証するMini",
    version="1.0.0"
)


class ShadowRunRequest(BaseModel):
    """ShadowRunリクエストモデル"""
    original_text: str
    reduced_text: str
    operation: Optional[str] = "clarify"
    batch_mode: Optional[bool] = False  # バッチモード（複数回実行）
    n_trials: Optional[int] = 3  # バッチモードでの試行回数


class ShadowRunResponse(BaseModel):
    """ShadowRunレスポンスモデル"""
    status: str
    result: Dict[str, Any]
    error: Optional[str] = None


@app.get("/health")
async def health():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "ShadowRunMini",
        "version": "1.0.0"
    }


@app.post("/shadow_run/compare", response_model=ShadowRunResponse)
async def shadow_run_compare(request: ShadowRunRequest) -> ShadowRunResponse:
    """
    削った版と削らない版を並行で実行し、挙動を比較する
    
    Parameters
    ----------
    request : ShadowRunRequest
        ShadowRunリクエスト
    
    Returns
    -------
    ShadowRunResponse
        比較結果
    """
    try:
        if request.batch_mode:
            # バッチモード：複数回実行して安定性を評価
            result = await batch_compare(
                original_text=request.original_text,
                reduced_text=request.reduced_text,
                operation=request.operation,
                n_trials=request.n_trials
            )
        else:
            # 単一実行：1回だけ比較
            result = await compare_behaviors(
                original_text=request.original_text,
                reduced_text=request.reduced_text,
                operation=request.operation
            )
        
        return ShadowRunResponse(
            status="ok",
            result=result
        )
    
    except Exception as e:
        logger.error(f"[ShadowRunMini] Comparison failed: {e}")
        return ShadowRunResponse(
            status="error",
            result={},
            error=str(e)
        )


@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "service": "ShadowRun Mini Service",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "compare": "/shadow_run/compare (POST)"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8310)



