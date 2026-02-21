"""
generate_mini.py
Generate Mini Service - FastAPI アプリケーション

コード生成専門MiniノードのZero-Token通信エンドポイント
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
import logging
import os

# ZeroToken typesをインポート
try:
    from no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse
except ImportError:
    # フォールバック: 直接定義 (開発用)
    class ZeroTokenRequest(BaseModel):
        op: str
        intent: str
        args: Dict[str, Any] = {}
        mode: str = "zero_token"

    class ZeroTokenResponse(BaseModel):
        result: str
        next: Optional[str] = None
        confidence: float = 1.0
        data: Optional[Dict[str, Any]] = None
        error: Optional[Dict[str, Any]] = None

app = FastAPI(title="Generate Mini Service", version="1.0.0")

logger = logging.getLogger("generate_mini")

# 環境変数
MINI_ID = os.getenv("MINI_ID", "mini_generate_default")
MINI_PORT = int(os.getenv("MINI_PORT", "8304"))

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": MINI_ID,
        "role": "code_generation_specialist",
        "version": "1.0.0"
    }

@app.post("/zero_token/execute")
async def zero_token_execute(request: ZeroTokenRequest) -> Dict[str, Any]:
    """
    ゼロトークン通信実行エンドポイント
    
    記号ベースで Generate 処理を実行し、記号ベースで結果を返す
    """
    if request.op != "generate":
        response = ZeroTokenResponse(
            result="error",
            next="abort",
            confidence=0.0,
            error={
                "code": "INVALID_OP",
                "message": f"GenerateMini only supports 'generate' operation, got '{request.op}'",
                "suggestion": "abort"
            }
        )
        return response.model_dump() if hasattr(response, 'model_dump') else response.dict()
    
    logger.info(f"[GenerateMini] Received zero-token request: {request.dict() if hasattr(request, 'dict') else request.model_dump()}")
    
    try:
        # 記号ベースでコード生成を実行
        intent = request.intent
        args = request.args or {}
        
        # 生成対象の情報を取得
        target_name = args.get("name", "")
        target_type = args.get("type", "mini")  # mini, function, class, etc.
        task = args.get("task", intent)
        
        # 簡易的なコード生成（実際の実装では LLM やテンプレートエンジンを使用）
        generated_code = _generate_code(target_name, target_type, task, args)
        
        # 生成結果を記号で返す
        response = ZeroTokenResponse(
            result="ok",
            next="check",  # 生成後は必ずチェックが必要
            confidence=0.85,
            data={
                "generated": {
                    "target": target_name or "unknown",
                    "type": target_type,
                    "code": generated_code,
                    "files": [f"{target_name}.py"] if target_name else [],
                    "status": "created"
                }
            }
        )
        return response.model_dump() if hasattr(response, 'model_dump') else response.dict()
    
    except Exception as e:
        logger.error(f"[GenerateMini] Zero-Token execute failed: {e}")
        import traceback
        error_trace = traceback.format_exc()
        
        response = ZeroTokenResponse(
            result="error",
            next="abort",
            confidence=0.0,
            error={
                "code": "GENERATION_ERROR",
                "message": str(e),
                "traceback": error_trace.split('\n')[-5:],
                "suggestion": "retry"
            }
        )
        return response.model_dump() if hasattr(response, 'model_dump') else response.dict()

def _generate_code(name: str, type: str, task: str, args: Dict[str, Any]) -> str:
    """
    コード生成の簡易実装
    
    Parameters
    ----------
    name : str
        生成対象の名前
    type : str
        生成タイプ（mini, function, class など）
    task : str
        タスク内容
    args : Dict[str, Any]
        追加引数
    
    Returns
    -------
    str
        生成されたコード
    """
    if type == "mini":
        # Mini のテンプレート生成
        mini_name = name.replace("_mini", "").replace("Mini", "")
        port = args.get("port", 9000)
        
        code = f'''"""
{mini_name}_mini.py
{mini_name.title()} Mini - FastAPI アプリケーション
"""
from fastapi import FastAPI
from typing import Dict, Any

app = FastAPI(title="{mini_name.title()} Mini Service", version="1.0.0")

@app.get("/health")
async def health():
    return {{"status": "ok", "service": "{name}"}}

@app.post("/execute")
async def execute(request: Dict[str, Any]) -> Dict[str, Any]:
    """
    実行エンドポイント
    """
    # TODO: 実装
    return {{"status": "ok", "result": "not_implemented"}}
'''
        return code
    else:
        # その他のタイプは簡易実装
        return f"# Generated code for {name} ({type})\n# Task: {task}\n# TODO: Implement"

@app.get("/")
async def root():
    """
    ルートエンドポイント
    """
    return {
        "service": "Generate Mini Service",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "generate": "/zero_token/execute (POST)"
        }
    }

# ====== 起動テスト用 ======
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Generate Mini Service を起動します...")
    print(f"Mini ID: {MINI_ID}")
    print(f"Port: {MINI_PORT}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )




