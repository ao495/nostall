"""
service.py
Self-AuditMini - FastAPI サーバー

過去のReasoningLogを解析して自己評価スコアを算出する
"""
import sys
import logging
from pathlib import Path
from typing import Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

# 相対インポートを絶対インポートに変更
try:
    from .audit_core import compute_self_audit
except ImportError:
    from no_stall.minis.self_audit_mini.audit_core import compute_self_audit

logger = logging.getLogger("self_audit_mini")
logger.setLevel(logging.INFO)

app = FastAPI(title="Self-AuditMini", version="1.0")


@app.get("/self_audit/analyze")
async def analyze_reasoning_logs(days: int = Query(7, ge=1, le=30, description="過去何日分を解析するか")):
    """
    ReasoningLogを解析して自己評価スコアを算出
    
    Query Parameters:
        days: 過去何日分を解析するか（デフォルト: 7、最大: 30）
    
    Returns:
        Self-Audit結果
        - status: "ok" or "no_data"
        - timestamp: 解析実行時刻
        - period_days: 解析期間（日数）
        - total_logs: 解析したログ総数
        - scores: 各種スコア
            - consistency_score: 一貫性スコア（0.0-1.0）
            - drift_rate: ドリフト率（0.0-1.0、高いほど変化が大きい）
            - insight_density: インサイト密度（0.0-1.0）
            - improvement_trend: 改善トレンド（-1.0-1.0）
            - overall_score: 総合スコア（0.0-1.0）
        - statistics: 統計情報
            - mini_stats: Mini別統計
            - task_stats: タスク別統計
    """
    try:
        result = compute_self_audit(days=days)
        
        if result["status"] == "no_data":
            logger.warning(f"[SelfAudit] No reasoning logs found for the past {days} days")
            return {
                "status": "no_data",
                "message": result["message"],
                "days": days
            }
        
        logger.info(
            f"[SelfAudit] Analysis completed: "
            f"total_logs={result['total_logs']}, "
            f"overall_score={result['scores']['overall_score']:.3f}"
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[SelfAudit] Error in analyze_reasoning_logs: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/self_audit/health")
async def health_check():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "Self-AuditMini",
        "version": "1.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8311)

