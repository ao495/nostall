"""
service.py
MetaAutoHealOptimizer - FastAPI サーバー

Auto-Heal週次レポートを解析してポリシーを自動最適化する
"""
import sys
import logging
from pathlib import Path
from typing import Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .optimizer_core import (
    optimize_policy,
    load_latest_report,
    load_current_policy,
    analyze_trends
)
from .experience_trainer import train_from_experience

logger = logging.getLogger("meta_autoheal_optimizer")
logger.setLevel(logging.INFO)

app = FastAPI(title="MetaAutoHealOptimizer", version="1.0")


@app.post("/optimize")
async def optimize():
    """
    ポリシー最適化を実行
    
    Returns:
        最適化結果
        - status: "optimized" or "no_reports" or "failed"
        - policy: 更新されたポリシー
        - trends: トレンド分析結果
        - previous_policy: 以前のポリシー
    """
    try:
        result = optimize_policy()
        
        if result["status"] == "no_reports":
            logger.warning("[MetaAutoHealOptimizer] No reports found for optimization")
            return result
        
        # CommitMiniに送信して方針確定（オプション）
        try:
            import requests
            policy_summary = {
                "auto_heal_threshold": result["policy"].get("auto_heal_threshold"),
                "priority_errors": result["policy"].get("priority_errors", []),
                "recommendations": result["policy"].get("recommendations", [])
            }
            
            commit_payload = {
                "text": f"Auto-Healポリシー更新: {policy_summary}",
                "operation": "update_policy"
            }
            
            requests.post(
                "http://127.0.0.1:8200/commander/commit",
                json=commit_payload,
                timeout=10
            )
            logger.info("[MetaAutoHealOptimizer] Policy update sent to CommitMini")
        except Exception as e:
            logger.debug(f"[MetaAutoHealOptimizer] Failed to send to CommitMini: {e}")
        
        # ReasoningLogMiniに記録
        try:
            import requests
            requests.post(
                "http://127.0.0.1:8310/reasoning/log",
                json={
                    "mini": "MetaAutoHealOptimizer",
                    "task": "policy_optimization",
                    "input": {
                        "report_analyzed": True,
                        "trend_direction": result["trends"].get("trend_direction", "unknown")
                    },
                    "decision": f"policy_updated_{result['status']}",
                    "outcome": "optimized" if result["status"] == "optimized" else "failed",
                    "context": {
                        "new_threshold": result["policy"].get("auto_heal_threshold"),
                        "priority_errors": result["policy"].get("priority_errors", []),
                        "trend_score": result["trends"].get("trend_score", 0)
                    }
                },
                timeout=3
            )
        except Exception as e:
            logger.debug(f"[MetaAutoHealOptimizer] Failed to log to ReasoningLogMini: {e}")
        
        logger.info(
            f"[MetaAutoHealOptimizer] Policy optimization completed: "
            f"status={result['status']}, threshold={result['policy'].get('auto_heal_threshold')}"
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[MetaAutoHealOptimizer] Error in optimize: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/policy")
async def get_policy():
    """
    現在のポリシーを取得
    
    Returns:
        現在のポリシー
    """
    try:
        policy = load_current_policy()
        return {
            "status": "ok",
            "policy": policy
        }
    except Exception as e:
        logger.error(f"[MetaAutoHealOptimizer] Error in get_policy: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/trends")
async def get_trends():
    """
    最新レポートからトレンドを取得
    
    Returns:
        トレンド分析結果
    """
    try:
        latest_report = load_latest_report()
        if not latest_report:
            return {
                "status": "no_reports",
                "message": "レポートが見つかりません"
            }
        
        historical_reports = load_multiple_reports(days=14)
        trends = analyze_trends(latest_report, historical_reports)
        
        return {
            "status": "ok",
            "trends": trends,
            "report_period": latest_report.get("period", "N/A")
        }
    except Exception as e:
        logger.error(f"[MetaAutoHealOptimizer] Error in get_trends: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.post("/train_experience")
async def train_experience(limit: int = 20, days: int = 7):
    """
    経験学習を実行（Auto-Heal失敗事例から学習）
    
    Args:
        limit: 最大学習事例数（デフォルト: 20）
        days: 過去何日分を対象にするか（デフォルト: 7）
    
    Returns:
        学習結果
        - status: "trained" or "no_failures"
        - cases_analyzed: 分析した事例数
        - new_rules: 生成された改善ルール
        - pattern_analysis: パターン分析結果
        - updated_policy: 更新されたポリシー
    """
    try:
        result = train_from_experience(limit=limit, days=days)
        
        if result["status"] == "no_failures":
            logger.info("[MetaAutoHealOptimizer] No failure cases found for training")
            return result
        
        # ReasoningLogMiniに記録
        try:
            import requests
            requests.post(
                "http://127.0.0.1:8310/reasoning/log",
                json={
                    "mini": "MetaAutoHealOptimizer",
                    "task": "experience_training",
                    "input": {
                        "cases_analyzed": result.get("cases_analyzed", 0),
                        "days": days,
                        "limit": limit
                    },
                    "decision": f"learned_{len(result.get('new_rules', []))}_rules",
                    "outcome": "trained",
                    "context": {
                        "new_rules": result.get("new_rules", []),
                        "pattern_analysis": result.get("pattern_analysis", {}),
                        "total_failures": result.get("pattern_analysis", {}).get("total_failures", 0)
                    }
                },
                timeout=3
            )
        except Exception as e:
            logger.debug(f"[MetaAutoHealOptimizer] Failed to log to ReasoningLogMini: {e}")
        
        logger.info(
            f"[MetaAutoHealOptimizer] Experience training completed: "
            f"{result.get('cases_analyzed', 0)} cases analyzed, "
            f"{len(result.get('new_rules', []))} new rules generated"
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[MetaAutoHealOptimizer] Error in train_experience: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


@app.get("/health")
async def health_check():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "MetaAutoHealOptimizer",
        "version": "1.0"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8314)

