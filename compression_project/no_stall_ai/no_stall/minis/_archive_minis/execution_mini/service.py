"""service.py - FastAPIエンドポイント"""

from fastapi import FastAPI, Body, Query
from typing import Optional, Dict, Any
import requests
from .exec_core import (
    run_external_reasoning,
    get_execution_history,
    get_execution_statistics,
    external_reasoning_cycle,
    speculative_execute
)

app = FastAPI(title="ExecutionMini v2", version="0.1")

VERIFIER_MINI_URL = "http://127.0.0.1:8410"


@app.post("/execute")
def execute(
    payload: dict = Body(..., description="推論リクエストのペイロード"),
    engine: str = Query("local", description="エンジン名（local, gpt, gemini, claude）"),
    safe_mode: bool = Query(True, description="安全モード（VerifierMini経由）"),
    api_key: Optional[str] = Query(None, description="APIキー（必要に応じて）")
):
    """外部推論を安全実行"""
    # 外部推論実行
    record = run_external_reasoning(payload, engine, safe_mode, api_key)
    
    # VerifierMiniで結果を検証
    verification = {}
    if safe_mode:
        try:
            output_text = str(record.get("result", {}))
            verifier_resp = requests.post(
                f"{VERIFIER_MINI_URL}/verify",
                json={
                    "content": output_text,
                    "source": f"execution_mini_{engine}",
                    "quality_threshold": 70.0
                },
                timeout=15
            )
            if verifier_resp.status_code == 200:
                verifier_data = verifier_resp.json()
                verification = verifier_data.get("verification", {})
            else:
                verification = {"error": f"VerifierMini HTTP {verifier_resp.status_code}"}
        except Exception as e:
            verification = {"error": str(e), "safe": False, "quality_score": 0, "passed": False}
    else:
        verification = {"safe": True, "quality_score": 100, "passed": True, "note": "safe_mode disabled"}
    
    return {
        "status": "ok",
        "execution": record,
        "verification": verification
    }


@app.get("/history")
def history(count: int = Query(10, ge=1, le=100)):
    """実行履歴を取得"""
    history_data = get_execution_history(count)
    return {"status": "ok", "history": history_data}


@app.get("/statistics")
def statistics():
    """実行統計を取得"""
    stats = get_execution_statistics()
    return {"status": "ok", "statistics": stats}


@app.post("/external_reason")
def external_reason(
    data: Dict[str, Any] = Body(..., description="外部推論リクエスト")
):
    """
    外部推論エントリーポイント
    
    Parameters
    ----------
    data : Dict[str, Any]
        {
            "prompt": str,  # 元のプロンプト
            "reasoning_code": str,  # LLM生成の推論コード（Python）
            "timeout": int (optional)  # 実行タイムアウト（秒、デフォルト10）
        }
    
    Returns
    -------
    Dict[str, Any]
        外部推論結果と検証結果
    """
    prompt = data.get("prompt", "")
    reasoning_code = data.get("reasoning_code", "")
    timeout = data.get("timeout", 10)
    
    if not reasoning_code:
        return {
            "status": "error",
            "message": "reasoning_code is required"
        }
    
    if not isinstance(reasoning_code, str):
        return {
            "status": "error",
            "message": "reasoning_code must be a string"
        }
    
    try:
        result = external_reasoning_cycle(prompt, reasoning_code, timeout=timeout)
        return {
            "status": "ok",
            "external_reasoning": result
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "external_reasoning": {
                "prompt": prompt,
                "result": {"status": "error", "error": str(e)},
                "verification": {"safe": False, "passed": False}
            }
        }


@app.post("/execute/speculative")
def execute_speculative(
    payload: Dict[str, Any] = Body(..., description="推論リクエストのペイロード"),
    draft_engine: str = Query("local", description="ドラフト生成に使う軽量エンジン"),
    n_candidates: int = Query(3, ge=1, le=8, description="生成する候補数"),
    quality_threshold: float = Query(70.0, ge=0.0, le=100.0, description="品質スコアの閾値"),
    api_key: Optional[str] = Query(None, description="APIキー（必要に応じて）"),
    adaptive: bool = Query(False, description="Nano負荷に応じて自動調整するかどうか")
):
    """
    Speculative実行：軽量エンジンで複数候補を生成 → VerifierMiniで評価 → ベストを選択
    
    adaptive=True の場合、NanoCoreの負荷状態に応じて n_candidates と quality_threshold を自動調整します。
    """
    try:
        result = speculative_execute(
            payload=payload,
            draft_engine=draft_engine,
            verify_engine=None,  # v1では未使用
            n_candidates=n_candidates,
            quality_threshold=quality_threshold,
            api_key=api_key,
            adaptive=adaptive
        )
        return {
            "status": "ok",
            "speculative": result
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "speculative": {
                "mode": "speculative",
                "success": False,
                "error": str(e)
            }
        }


@app.get("/health")
def health():
    """ヘルスチェックエンドポイント"""
    return {"status": "alive", "service": "ExecutionMini"}

