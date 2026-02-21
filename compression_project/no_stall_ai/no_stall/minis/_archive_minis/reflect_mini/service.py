"""service.py - FastAPIエンドポイント"""

from fastapi import FastAPI, Body, Query
from typing import Optional
from .reflect_core import reflect_cycle, get_reflection_history, get_reflection_statistics, external_reflect_cycle

app = FastAPI(title="ReflectMini", version="1.0")


@app.post("/reflect")
def reflect_api(
    prompt: str = Body(..., description="推論プロンプト"),
    engine: str = Body("local", description="エンジン名（local, gpt, gemini, claude）"),
    max_retries: int = Body(2, description="最大再試行回数"),
    quality_threshold: float = Body(70.0, description="品質スコアの閾値"),
    api_key: Optional[str] = Body(None, description="APIキー（必要に応じて）")
):
    """Verifier結果を元に再試行・改善を実施"""
    result = reflect_cycle(prompt, engine, max_retries, quality_threshold, api_key)
    return {"status": "ok", "reflection": result}


@app.get("/health")
def health():
    """ヘルスチェック"""
    return {"status": "alive", "service": "ReflectMini"}


@app.get("/history")
def history(count: int = Query(10, ge=1, le=100)):
    """改善履歴を取得"""
    history_data = get_reflection_history(count)
    return {"status": "ok", "history": history_data}


@app.get("/statistics")
def statistics():
    """改善統計を取得"""
    stats = get_reflection_statistics()
    return {"status": "ok", "statistics": stats}


@app.post("/reflect/external")
def reflect_external(
    prompt: str = Body(..., description="推論プロンプト"),
    engine: str = Body("local", description="コード生成に使うエンジン"),
    max_retries: int = Body(2, ge=1, le=5, description="最大再試行回数"),
    quality_threshold: float = Body(70.0, ge=0.0, le=100.0, description="品質スコアの閾値"),
    api_key: Optional[str] = Body(None, description="APIキー（必要に応じて）"),
    timeout: int = Body(10, ge=1, le=60, description="コード実行タイムアウト（秒）")
):
    """
    外部化推論版 ARC：コード生成→実行→検証→再試行
    """
    reflection = external_reflect_cycle(
        prompt=prompt,
        engine=engine,
        max_retries=max_retries,
        quality_threshold=quality_threshold,
        api_key=api_key,
        timeout=timeout
    )
    return {
        "status": "ok",
        "reflection": reflection
    }

