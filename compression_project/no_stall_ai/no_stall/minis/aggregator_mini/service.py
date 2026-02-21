"""
service.py - Aggregator Mini の FastAPI エンドポイント

提供エンドポイント:
- POST /aggregate: Mini名と出力を蓄積更新
- GET /next_step: 状態から次のMini候補を返す
- POST /log_score: Mini結果を受けて信頼度更新
- GET /state: 状態サマリーを取得
"""

import argparse
import sys
from pathlib import Path
from typing import Dict, Any, Optional
from fastapi import FastAPI, Body, HTTPException
from pydantic import BaseModel
import uvicorn

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # compression_projectまで
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall_ai.no_stall.minis.aggregator_mini.aggregator_core import AggregatorCore

app = FastAPI(title="AggregatorMini", version="1.0.0")
service_name = "aggregator_mini"
service_port = 8320

# AggregatorCore インスタンス
aggregator_core = AggregatorCore()


# ==================== Pydantic Models ====================

class AggregateRequest(BaseModel):
    """POST /aggregate のリクエスト"""
    mini_name: str
    output: Any
    metadata: Optional[Dict[str, Any]] = None


class LogScoreRequest(BaseModel):
    """POST /log_score のリクエスト"""
    mini_name: str
    success: bool
    score: Optional[float] = None
    metadata: Optional[Dict[str, Any]] = None


class NextStepRequest(BaseModel):
    """GET /next_step のリクエスト（オプション）"""
    current_task: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


# ==================== Health Check ====================

@app.get("/health")
def health():
    """ヘルスチェック"""
    return {"status": "ok", "mini": service_name, "port": service_port}


# ==================== Core Endpoints ====================

@app.post("/aggregate")
def aggregate(req: AggregateRequest):
    """
    Mini名と出力を蓄積更新
    
    Args:
        req: AggregateRequest（mini_name, output, metadata）
    
    Returns:
        更新結果
    """
    try:
        result = aggregator_core.aggregate(
            mini_name=req.mini_name,
            output=req.output,
            metadata=req.metadata,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Aggregate error: {str(e)}")


@app.get("/next_step")
def next_step(
    current_task: Optional[str] = None,
    context: Optional[Dict[str, Any]] = None,
):
    """
    状態から次のMini候補を返す
    
    Args:
        current_task: 現在のタスク（クエリパラメータ）
        context: 追加コンテキスト（クエリパラメータ、JSON形式）
    
    Returns:
        次のMini候補とその理由
    """
    try:
        # context が文字列の場合は JSON としてパース
        if isinstance(context, str):
            import json
            context = json.loads(context)
        
        result = aggregator_core.get_next_step(
            current_task=current_task,
            context=context,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Next step error: {str(e)}")


@app.post("/next_step")
def next_step_post(req: Optional[NextStepRequest] = Body(None)):
    """
    状態から次のMini候補を返す（POST版）
    
    Args:
        req: NextStepRequest（current_task, context）
    
    Returns:
        次のMini候補とその理由
    """
    try:
        if req is None:
            req = NextStepRequest()
        
        result = aggregator_core.get_next_step(
            current_task=req.current_task,
            context=req.context,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Next step error: {str(e)}")


@app.post("/log_score")
def log_score(req: LogScoreRequest):
    """
    Mini結果を受けて信頼度更新
    
    Args:
        req: LogScoreRequest（mini_name, success, score, metadata）
    
    Returns:
        更新結果
    """
    try:
        result = aggregator_core.log_score(
            mini_name=req.mini_name,
            success=req.success,
            score=req.score,
            metadata=req.metadata,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Log score error: {str(e)}")


@app.get("/state")
def get_state():
    """
    状態サマリーを取得
    
    Returns:
        状態サマリー
    """
    try:
        summary = aggregator_core.get_state_summary()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Get state error: {str(e)}")


# ==================== Main ====================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aggregator Mini Service")
    parser.add_argument("--port", type=int, default=service_port, help="Port number")
    args = parser.parse_args()
    
    print(f"[{service_name}] Starting on port {args.port}")
    uvicorn.run(app, host="127.0.0.1", port=args.port)

