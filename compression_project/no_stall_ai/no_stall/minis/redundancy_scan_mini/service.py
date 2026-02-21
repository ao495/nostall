"""
redundancy_scan_mini/service.py
RedundancyScanMini Service - FastAPI アプリケーション

冗長表現の候補を出すMini（削らない）
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import logging

from .redundancy_scan_core import scan_redundancy

logger = logging.getLogger("redundancy_scan_mini")

app = FastAPI(
    title="RedundancyScan Mini Service",
    description="RedundancyScan Mini - 冗長表現の候補を出すMini",
    version="1.0.0"
)


class RedundancyScanRequest(BaseModel):
    """RedundancyScanリクエストモデル"""
    text: str


class RedundancyScanResponse(BaseModel):
    """RedundancyScanレスポンスモデル"""
    status: str
    result: Dict[str, Any]
    error: Optional[str] = None


@app.get("/health")
async def health():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "RedundancyScanMini",
        "version": "1.0.0"
    }


@app.post("/redundancy_scan/scan", response_model=RedundancyScanResponse)
async def redundancy_scan(request: RedundancyScanRequest) -> RedundancyScanResponse:
    """
    冗長表現をスキャンして候補を出す
    
    注意: 削除はしない。候補だけを返す。
    
    Parameters
    ----------
    request : RedundancyScanRequest
        RedundancyScanリクエスト
    
    Returns
    -------
    RedundancyScanResponse
        スキャン結果
    """
    try:
        result = scan_redundancy(request.text)
        
        return RedundancyScanResponse(
            status="ok",
            result=result
        )
    
    except Exception as e:
        logger.error(f"[RedundancyScanMini] Scan failed: {e}")
        return RedundancyScanResponse(
            status="error",
            result={},
            error=str(e)
        )


@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "service": "RedundancyScan Mini Service",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "scan": "/redundancy_scan/scan (POST)"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8311)



