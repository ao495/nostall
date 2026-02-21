"""
service.py
ErrorDetectMini - FastAPI サーバー

エラー検知と自己修復エンジン
"""
import sys
import logging
from pathlib import Path
from typing import Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException, Body
from pydantic import BaseModel
from typing import Dict, Any

# 相対インポートを絶対インポートに変更
try:
    from .detect_core import process_error_report
except ImportError:
    from no_stall.minis.error_detect_mini.detect_core import process_error_report

logger = logging.getLogger("error_detect_mini")
logger.setLevel(logging.INFO)

app = FastAPI(title="ErrorDetectMini", version="1.0")


class ErrorReport(BaseModel):
    """エラーレポートのリクエストモデル"""
    source: str
    error: str
    traceback: Optional[str] = None
    mode: Optional[str] = None  # "safe", "auto", or None (ポリシーに基づいて自動選択)
    context: Optional[Dict[str, Any]] = None


@app.post("/error/report")
async def report_error(report: ErrorReport):
    """
    エラーレポートを受け取って処理
    
    Request Body:
    {
        "source": "Commander",
        "error": "ModuleNotFoundError: No module named 'xyz'",
        "traceback": "...",
        "mode": "safe",
        "context": {}
    }
    
    Returns:
        エラー検知・分類結果と修復案
    """
    try:
        result = process_error_report(
            source=report.source,
            error=report.error,
            traceback=report.traceback,
            mode=report.mode
        )
        
        # ReasoningLogMiniに記録（エラー検知も思考トレースとして記録）
        try:
            import requests
            
            # エラー検知の記録
            log_data = {
                "mini": "ErrorDetectMini",
                "task": "error_detection" if report.mode == "safe" else "auto_heal",
                "input": {
                    "source": report.source,
                    "error": report.error[:200]
                },
                "decision": f"detected_{result['classification']['type']}",
                "outcome": result["fix_suggestion"]["action"],
                "context": {
                    "error_type": result["classification"]["type"],
                    "confidence": result["classification"]["confidence"],
                    "mode": report.mode,
                    "risk_level": result["fix_suggestion"]["risk_level"]
                }
            }
            
            # Auto-Healが実行された場合は結果も記録
            if "auto_heal" in result:
                heal_result = result["auto_heal"]
                log_data["result"] = {
                    "fix_plan": result["fix_suggestion"].get("command", ""),
                    "success": heal_result.get("success", False),
                    "latency": heal_result.get("latency", 0.0),
                    "steps": heal_result.get("steps", [])
                }
                log_data["outcome"] = "healed" if heal_result.get("success") else "heal_failed"
            
            requests.post(
                "http://127.0.0.1:8310/reasoning/log",
                json=log_data,
                timeout=3
            )
        except Exception as e:
            logger.debug(f"[ErrorDetect] Failed to log to ReasoningLogMini: {e}")
        
        return result
        
    except Exception as e:
        logger.error(f"[ErrorDetect] Error in report_error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/error/health")
async def health_check():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "ErrorDetectMini",
        "version": "1.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8312)

