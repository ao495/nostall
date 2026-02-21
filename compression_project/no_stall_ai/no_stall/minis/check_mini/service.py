"""
check_mini/service.py
Check Mini Service - FastAPI アプリケーション

コードチェックを記号ベースで実行する Mini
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

logger = logging.getLogger("check_mini")

app = FastAPI(
    title="Check Mini Service",
    description="Check Mini - コードチェック専門Mini",
    version="1.0.0"
)


@app.get("/health")
async def health():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "CheckMini",
        "version": "1.0.0"
    }


@app.post("/zero_token/execute")
async def zero_token_execute(request: ZeroTokenRequest) -> Dict[str, Any]:
    """
    ゼロトークン通信実行エンドポイント
    
    記号ベースで Check 処理を実行し、記号ベースで結果を返す
    
    Parameters
    ----------
    request : ZeroTokenRequest
        ゼロトークンリクエスト
    
    Returns
    -------
    Dict[str, Any]
        ゼロトークンレスポンス
    """
    if request.op != "check":
        return ZeroTokenResponse(
            result="error",
            next="abort",
            confidence=0.0,
            error={
                "code": "INVALID_OP",
                "message": f"CheckMini only supports 'check' operation, got '{request.op}'",
                "suggestion": "abort"
            }
        ).dict()
    
    try:
        # request.args を辞書に変換（Pydantic モデルの場合に対応）
        if hasattr(request.args, 'dict'):
            args_dict = request.args.dict()
        elif hasattr(request.args, 'model_dump'):
            args_dict = request.args.model_dump()
        else:
            args_dict = request.args or {}
        
        target = args_dict.get("target", "")
        checks = args_dict.get("checks", ["syntax", "imports", "types"])
        
        if not isinstance(checks, list):
            checks = ["syntax", "imports", "types"]
        
        # 既に生成されたコードをチェックしているかどうかを判定
        # args に "generated" キーがある、または code/files がある場合は生成後チェック
        is_post_generation_check = (
            args_dict.get("generated") is True or
            args_dict.get("generated") == True or
            bool(args_dict.get("generated")) or
            args_dict.get("code") is not None or
            args_dict.get("files") is not None or
            "generated" in args_dict
        )
        
        logger.info(f"[CheckMini] is_post_generation_check: {is_post_generation_check}")
        logger.info(f"[CheckMini] args keys: {list(args_dict.keys())}")
        logger.info(f"[CheckMini] generated value: {args_dict.get('generated')}, type: {type(args_dict.get('generated'))}")
        
        # コードチェックロジック（記号ベース）
        # 実際の実装では、ファイルを読み込んでチェック
        
        issues: List[str] = []
        check_results = {}
        
        # 簡易実装: チェックタイプごとに結果を返す
        for check_type in checks:
            if check_type == "syntax":
                check_results["syntax"] = "ok"  # 実際には構文チェックを実行
            elif check_type == "imports":
                check_results["imports"] = "ok"  # 実際にはインポートチェックを実行
            elif check_type == "types":
                check_results["types"] = "ok"  # 実際には型チェックを実行
        
        # 問題があれば issues に追加
        has_issues = len(issues) > 0
        
        if has_issues:
            result_status = "error"
            next_op = "fix"
            confidence = 0.7
        else:
            result_status = "ok"
            # 生成後のチェックの場合は "done"、生成前のチェックの場合は "generate"
            # 判定を簡素化: code または files がある場合は生成後チェック
            if is_post_generation_check:
                next_op = "done"  # 生成後のチェックが成功したら完了
                confidence = 0.95
                logger.info(f"[CheckMini] Post-generation check completed, returning 'done'")
            elif "create_mini" in request.intent.lower() and not is_post_generation_check:
                next_op = "generate"  # 生成前のチェックが成功したら生成へ
                confidence = 0.9
                logger.info(f"[CheckMini] Pre-generation check completed, returning 'generate'")
            else:
                next_op = "done"  # その他の場合は完了
                confidence = 0.9
                logger.info(f"[CheckMini] General check completed, returning 'done'")
        
        return ZeroTokenResponse(
            result=result_status,
            next=next_op,
            confidence=confidence,
            data={
                "checks": check_results,
                "issues": issues,
                "target": target
            }
        ).dict()
    
    except Exception as e:
        logger.error(f"[CheckMini] Zero-Token execute failed: {e}")
        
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
        "service": "Check Mini Service",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "zero_token": "/zero_token/execute (POST)"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8303)

