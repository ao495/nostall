"""
stability_judge_mini/service.py
StabilityJudgeMini Service - FastAPI アプリケーション

挙動一致率を評価するMini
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

from .stability_judge_core import (
    judge_stability,
    judge_from_shadow_run_results,
    generate_stability_report,
    StabilityResult
)

logger = logging.getLogger("stability_judge_mini")

app = FastAPI(
    title="StabilityJudge Mini Service",
    description="StabilityJudge Mini - 挙動一致率を評価するMini",
    version="1.0.0"
)


class StabilityJudgeRequest(BaseModel):
    """StabilityJudgeリクエストモデル"""
    comparison_results: Optional[List[Dict[str, Any]]] = None
    shadow_run_results: Optional[Dict[str, Any]] = None
    stability_threshold: Optional[float] = 0.8


class StabilityJudgeResponse(BaseModel):
    """StabilityJudgeレスポンスモデル"""
    status: str
    result: Dict[str, Any]
    error: Optional[str] = None


@app.get("/health")
async def health():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "StabilityJudgeMini",
        "version": "1.0.0"
    }


@app.post("/stability_judge/evaluate", response_model=StabilityJudgeResponse)
async def stability_judge_evaluate(request: StabilityJudgeRequest) -> StabilityJudgeResponse:
    """
    挙動の安定性を評価する
    
    Parameters
    ----------
    request : StabilityJudgeRequest
        StabilityJudgeリクエスト
    
    Returns
    -------
    StabilityJudgeResponse
        評価結果
    """
    try:
        if request.shadow_run_results:
            # ShadowRunMiniの結果から判定
            stability_result = judge_from_shadow_run_results(request.shadow_run_results)
            report = generate_stability_report(stability_result, request.shadow_run_results)
        elif request.comparison_results:
            # 比較結果のリストから判定
            stability_result = judge_stability(
                request.comparison_results,
                request.stability_threshold
            )
            report = generate_stability_report(stability_result)
        else:
            raise ValueError("comparison_results または shadow_run_results のいずれかが必要です")
        
        return StabilityJudgeResponse(
            status="ok",
            result={
                "stability_result": stability_result.to_dict(),
                "report": report
            }
        )
    
    except Exception as e:
        logger.error(f"[StabilityJudgeMini] Evaluation failed: {e}")
        return StabilityJudgeResponse(
            status="error",
            result={},
            error=str(e)
        )


@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "service": "StabilityJudge Mini Service",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "evaluate": "/stability_judge/evaluate (POST)"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8312)



