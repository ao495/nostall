"""
logger_api.py
LoggerMini HTTP API

PowerShellやその他の外部ツールからLoggerMiniにログを送信するためのHTTP API
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
from pathlib import Path
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.mini_services.logger_mini import LoggerMini, LoggerConfig

# LoggerMiniインスタンスを作成
_logger_instance: Optional[LoggerMini] = None


def get_logger() -> LoggerMini:
    """LoggerMiniインスタンスを取得（シングルトン）"""
    global _logger_instance
    
    if _logger_instance is None:
        base_dir = Path(__file__).resolve().parents[1]
        _logger_instance = LoggerMini(LoggerConfig(base_dir=base_dir))
    
    return _logger_instance


# FastAPIアプリを作成
app = FastAPI(title="LoggerMini API", version="1.0.0")


# リクエストモデル
class ErrorLogRequest(BaseModel):
    message: str
    context: Optional[Dict[str, Any]] = None
    source: Optional[str] = None
    timestamp: Optional[str] = None


class CommandLogRequest(BaseModel):
    command: str
    cwd: Optional[str] = None
    exit_code: Optional[int] = None
    stderr: Optional[str] = None
    shell: Optional[str] = None
    timestamp: Optional[str] = None


class NavigationLogRequest(BaseModel):
    path: str
    reason: str = "cd"
    source: Optional[str] = None
    timestamp: Optional[str] = None


class EventLogRequest(BaseModel):
    event_type: str
    category: str
    payload: Dict[str, Any]
    source: Optional[str] = None
    timestamp: Optional[str] = None


# エンドポイント
@app.post("/logger/error")
async def log_error(request: ErrorLogRequest):
    """エラーログを記録"""
    try:
        logger = get_logger()
        logger.log_error(
            message=request.message,
            context=request.context or {},
            source=request.source or "api"
        )
        return {"status": "ok", "message": "Error logged"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/logger/command")
async def log_command(request: CommandLogRequest):
    """コマンドログを記録"""
    try:
        logger = get_logger()
        logger.log_command(
            command=request.command,
            cwd=request.cwd,
            exit_code=request.exit_code,
            stderr=request.stderr,
            shell=request.shell
        )
        return {"status": "ok", "message": "Command logged"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/logger/navigation")
async def log_navigation(request: NavigationLogRequest):
    """ナビゲーションログを記録"""
    try:
        logger = get_logger()
        logger.log_navigation(
            path=request.path,
            reason=request.reason,
            source=request.source
        )
        return {"status": "ok", "message": "Navigation logged"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/logger/event")
async def log_event(request: EventLogRequest):
    """汎用イベントログを記録"""
    try:
        logger = get_logger()
        logger.log_event(
            event_type=request.event_type,
            category=request.category,
            payload=request.payload,
            source=request.source
        )
        return {"status": "ok", "message": "Event logged"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/logger/summary")
async def get_summary():
    """今日のログサマリーを取得"""
    try:
        logger = get_logger()
        summary = logger.get_summary_today()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
async def health():
    """ヘルスチェック"""
    return {"status": "ok", "service": "logger_api"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8201)











