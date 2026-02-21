"""service.py - FastAPIエンドポイント"""

from fastapi import FastAPI, Body, Query
from typing import Optional
from .verifier_core import verify_output, get_verification_history, get_verification_statistics

app = FastAPI(title="VerifierMini", version="1.0")


@app.post("/verify")
def verify_api(
    content: str = Body(..., description="評価するコンテンツ"),
    source: str = Body("execution_mini", description="入力元（Mini名など）"),
    quality_threshold: Optional[float] = Body(70.0, description="品質スコアの閾値")
):
    """Guard + QAによる安全性・品質評価"""
    result = verify_output(content, source, quality_threshold or 70.0)
    return {"status": "ok", "verification": result}


@app.get("/health")
def health():
    """ヘルスチェック"""
    return {"status": "alive", "service": "VerifierMini"}


@app.get("/history")
def history(count: int = Query(10, ge=1, le=100)):
    """検証履歴を取得"""
    history_data = get_verification_history(count)
    return {"status": "ok", "history": history_data}


@app.get("/statistics")
def statistics():
    """検証統計を取得"""
    stats = get_verification_statistics()
    return {"status": "ok", "statistics": stats}

