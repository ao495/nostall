"""
app.py
ExecutionMini - FastAPIエンドポイント
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # mini_execution/ -> minis/ -> no_stall/ -> no_stall_ai/ -> compression_project/
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional
import json

from .executor import CodeExecutor

app = FastAPI(title="ExecutionMini", version="1.0.0")


class ExecutionRequest(BaseModel):
    """コード実行リクエスト"""
    language: str  # "python" または "powershell"
    code: str
    timeout: Optional[float] = None
    max_attempts: Optional[int] = None


@app.post("/execution/run")
async def execution_run(req: ExecutionRequest):
    """
    コードを実行し、エラーがあれば自動修復して再実行
    
    Parameters
    ----------
    req : ExecutionRequest
        実行リクエスト
        
    Returns
    -------
    dict
        実行結果
    """
    try:
        # 言語の検証
        language_lower = req.language.lower()
        if language_lower not in ("python", "powershell", "ps", "pwsh"):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported language: {req.language}. Supported: python, powershell"
            )
        
        # タイムアウトと最大試行回数を設定
        timeout = req.timeout if req.timeout is not None else 3.0
        max_attempts = req.max_attempts if req.max_attempts is not None else 3
        
        # 実行
        executor = CodeExecutor(timeout=timeout)
        result = executor.execute_with_repair(
            language=req.language,
            code=req.code,
            max_attempts=max_attempts
        )
        
        return JSONResponse(content=result, status_code=200)
        
    except HTTPException:
        raise
    except Exception as e:
        return JSONResponse(
            content={
                "status": "error",
                "message": str(e),
                "success": False
            },
            status_code=500
        )


@app.get("/execution/health")
async def execution_health():
    """ヘルスチェック"""
    return {"status": "ok", "service": "execution"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8130)







