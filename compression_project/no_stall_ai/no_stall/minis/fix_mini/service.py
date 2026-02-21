"""
fix_mini/service.py
Fix Mini Service - FastAPI アプリケーション

エラー修正を記号ベースで実行する Mini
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

# FixMiniCore のインポート
try:
    from .fix_core import FixMiniCore
except ImportError:
    try:
        from no_stall.minis.fix_mini.fix_core import FixMiniCore
    except ImportError:
        from no_stall_ai.no_stall.minis.fix_mini.fix_core import FixMiniCore

# Zero-Token Protocol のインポート
try:
    from no_stall_ai.no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse
    ZERO_TOKEN_TYPES_AVAILABLE = True
except ImportError:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse
        ZERO_TOKEN_TYPES_AVAILABLE = True
    except ImportError:
        ZERO_TOKEN_TYPES_AVAILABLE = False
        class ZeroTokenRequest(BaseModel):
            op: str
            intent: str
            args: Dict[str, Any]
            mode: str = "zero_token"
        
        class ZeroTokenResponse(BaseModel):
            result: str
            next: Optional[str] = None
            confidence: float = 1.0
            data: Optional[Dict[str, Any]] = None
            error: Optional[Dict[str, Any]] = None

logger = logging.getLogger("fix_mini")

app = FastAPI(
    title="Fix Mini Service",
    description="Fix Mini - エラー修正専門Mini",
    version="1.0.0"
)

# FixMiniCore インスタンス（シングルトン）
_fix_core_instance = None


def get_fix_core() -> FixMiniCore:
    """FixMiniCore インスタンスを取得（シングルトン）"""
    global _fix_core_instance
    if _fix_core_instance is None:
        _fix_core_instance = FixMiniCore()
        logger.info("[FixMini] FixMiniCore instance created")
    return _fix_core_instance


@app.get("/health")
async def health():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "FixMini",
        "version": "1.0.0"
    }


@app.post("/zero_token/execute")
async def zero_token_execute(request: ZeroTokenRequest) -> Dict[str, Any]:
    """
    ゼロトークン通信実行エンドポイント
    
    記号ベースで Fix 処理を実行し、記号ベースで結果を返す
    
    Parameters
    ----------
    request : ZeroTokenRequest
        ゼロトークンリクエスト
    
    Returns
    -------
    Dict[str, Any]
        ゼロトークンレスポンス
    """
    if request.op != "fix":
        return ZeroTokenResponse(
            result="error",
            next="abort",
            confidence=0.0,
            error={
                "code": "INVALID_OP",
                "message": f"FixMini only supports 'fix' operation, got '{request.op}'",
                "suggestion": "abort"
            }
        ).dict()
    
    try:
        target = request.args.get("target", "")
        error_info = request.args.get("error", {})
        context = request.args.get("context", {})
        
        # エラー修正ロジック（記号ベース）
        # 実際の実装では、エラー情報から修正パッチを生成
        
        # 簡易実装: エラーコードから修正方法を推測
        error_code = error_info.get("code", "") if isinstance(error_info, dict) else str(error_info)
        
        patch = {}
        if "IMPORT" in error_code.upper():
            patch["type"] = "add_import"
            patch["target"] = target
            patch["imports"] = error_info.get("missing_module", []) if isinstance(error_info, dict) else []
        elif "SYNTAX" in error_code.upper():
            patch["type"] = "fix_syntax"
            patch["target"] = target
            patch["line"] = context.get("line", 0)
        else:
            patch["type"] = "generic_fix"
            patch["target"] = target
        
        confidence = 0.85 if patch else 0.5
        
        return ZeroTokenResponse(
            result="ok",
            next="check",
            confidence=confidence,
            data={
                "fixed": {
                    "target": target,
                    "patch": patch,
                    "verified": False  # チェックが必要
                }
            }
        ).dict()
    
    except Exception as e:
        logger.error(f"[FixMini] Zero-Token execute failed: {e}")
        
        return ZeroTokenResponse(
            result="error",
            next="abort",
            confidence=0.0,
            error={
                "code": "EXECUTION_ERROR",
                "message": str(e),
                "suggestion": "fallback_natural"
            }
        ).dict()


@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "service": "Fix Mini Service",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "zero_token": "/zero_token/execute (POST)",
            "recovery": "/api/recovery/execute (POST)"
        }
    }


# ==================== Recovery API ====================

class RecoveryRequest(BaseModel):
    """復旧リクエストモデル"""
    mini: str
    error_code: str
    action: str
    context: Dict[str, Any] = {}
    detected_by: Optional[str] = "FixMini"


@app.post("/api/recovery/execute")
async def execute_recovery(req: RecoveryRequest) -> Dict[str, Any]:
    """
    復旧アクションを実行するエンドポイント
    
    Parameters
    ----------
    req : RecoveryRequest
        復旧リクエスト
        - mini: Mini名（例: "ClarifyMini"）
        - error_code: エラーコード（例: "Errno10048"）
        - action: アクションID（例: "kill_process_on_port"）
        - context: アクションに必要なコンテキスト（例: {"port": 8301}）
        - detected_by: 検出元（例: "ErrorDetectMini"）
    
    Returns
    -------
    Dict[str, Any]
        実行結果
        {
            "success": bool,
            "action": str,
            "duration_ms": int,
            "detail": Dict[str, Any]
        }
    """
    try:
        core = get_fix_core()
        result = core.execute_recovery_plan(
            mini=req.mini,
            error_code=req.error_code,
            action=req.action,
            context=req.context,
            detected_by=req.detected_by or "FixMini",
        )
        return result
    except Exception as e:
        logger.exception(f"[FixMini] Recovery execution failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Recovery execution failed: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8302)

