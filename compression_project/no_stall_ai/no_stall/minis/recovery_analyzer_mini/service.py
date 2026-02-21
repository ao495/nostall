"""
service.py
Recovery Analyzer Mini Service - FastAPI サーバー

復旧ログを解析して Mini の健康状態を評価する API を提供する。
"""
from __future__ import annotations

import sys
import logging
from pathlib import Path
from typing import Dict, Any, Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, Query, Body
from pydantic import BaseModel
from pathlib import Path
import json
import httpx
import os
import time
import requests

# RecoveryAnalyzerCoreのインポート
try:
    from .analyzer_core import RecoveryAnalyzerCore
except ImportError:
    try:
        from no_stall_ai.no_stall.minis.recovery_analyzer_mini.analyzer_core import RecoveryAnalyzerCore
    except ImportError:
        from minis.recovery_analyzer_mini.analyzer_core import RecoveryAnalyzerCore

app = FastAPI(
    title="RecoveryAnalyzerMini",
    version="1.0.0",
    description="NoStall Recovery Analyzer - AI ナース機能"
)

_core = RecoveryAnalyzerCore()

# ロガー設定
logger = logging.getLogger("recovery_analyzer_mini")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    handler = logging.StreamHandler()
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

# ポリシーファイルのパス
POLICY_PATH = Path(__file__).resolve().parents[3] / "recovery_policy.json"

# Mini設定
MINI_PORT = int(os.getenv("RECOVERY_ANALYZER_PORT", "8330"))
MINI_ID = os.getenv("RECOVERY_ANALYZER_MINI_ID", "mini_recovery_analyzer_default")
NO_STALL_BASE_URL = os.getenv("NO_STALL_BASE_URL", "http://127.0.0.1:8100")


def ensure_hub_running(retries: int = 5, wait: float = 1.0) -> bool:
    """Hubが起動していることを確認"""
    hub_url = NO_STALL_BASE_URL
    health_endpoints = [
        f"{hub_url}/hub/minis/list",
        f"{hub_url}/cluster/metrics",
        f"{hub_url}/commander/minis/status"
    ]
    
    for attempt in range(retries):
        for endpoint in health_endpoints:
            try:
                response = requests.get(endpoint, timeout=2)
                if response.status_code == 200:
                    logger.info(f"[MiniBoot] Hub is already running at {hub_url}")
                    return True
            except Exception:
                continue
        
        if attempt < retries - 1:
            time.sleep(wait)
    
    logger.warning(f"[MiniBoot] Hub is not running at {hub_url}")
    return False


class PolicyUpdateRequest(BaseModel):
    """ポリシー更新リクエスト"""
    mini_name: Optional[str] = None
    field: str
    value: Any
    note: Optional[str] = None


@app.get("/health")
def health() -> Dict[str, Any]:
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "RecoveryAnalyzerMini",
        "version": "1.0.0"
    }


@app.get("/analyzer/summary")
def get_summary(hours: Optional[int] = Query(None, description="集計対象の時間範囲（時間単位）")) -> Dict[str, Any]:
    """
    復旧イベントの集計と健康スコアを返す。
    
    Query Parameters:
        hours: 集計対象の時間範囲（時間単位）、省略時は全期間
    
    Returns:
        {
            "status": "ok",
            "summary": {...},
            "health_scores": {...},
            "trends": [...],
            "suggestions": [...]
        }
    """
    try:
        summary = _core.summarize(hours=hours)
        scores = _core.compute_health_scores(summary)
        trends = _core.detect_degradation_trends(summary)
        suggestions = _core.suggest_improvements(summary, scores)
        
        return {
            "status": "ok",
            "summary": summary,
            "health_scores": scores,
            "trends": trends,
            "suggestions": suggestions,
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@app.get("/analyzer/healthscore")
def get_scores(hours: Optional[int] = Query(None, description="集計対象の時間範囲（時間単位）")) -> Dict[str, Any]:
    """
    Mini 別の健康スコアのみを返す。
    
    Query Parameters:
        hours: 集計対象の時間範囲（時間単位）、省略時は全期間
    
    Returns:
        {
            "status": "ok",
            "health_scores": {...}
        }
    """
    try:
        summary = _core.summarize(hours=hours)
        scores = _core.compute_health_scores(summary)
        
        return {
            "status": "ok",
            "health_scores": scores,
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@app.get("/analyzer/trends")
def get_trends(hours: Optional[int] = Query(24, description="集計対象の時間範囲（時間単位）")) -> Dict[str, Any]:
    """
    悪化傾向を検出して返す。
    
    Query Parameters:
        hours: 集計対象の時間範囲（時間単位）、デフォルトは24時間
    
    Returns:
        {
            "status": "ok",
            "trends": [...]
        }
    """
    try:
        summary = _core.summarize(hours=hours)
        trends = _core.detect_degradation_trends(summary)
        
        return {
            "status": "ok",
            "trends": trends,
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@app.get("/analyzer/suggestions")
def get_suggestions(hours: Optional[int] = Query(None, description="集計対象の時間範囲（時間単位）")) -> Dict[str, Any]:
    """
    改善案を提案する。
    
    Query Parameters:
        hours: 集計対象の時間範囲（時間単位）、省略時は全期間
    
    Returns:
        {
            "status": "ok",
            "suggestions": [...]
        }
    """
    try:
        summary = _core.summarize(hours=hours)
        scores = _core.compute_health_scores(summary)
        suggestions = _core.suggest_improvements(summary, scores)
        
        return {
            "status": "ok",
            "suggestions": suggestions,
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@app.post("/analyzer/update_policy")
def update_policy(req: PolicyUpdateRequest) -> Dict[str, Any]:
    """
    ポリシーを更新する（AIナースによる自己チューニング）。
    
    Request Body:
        {
            "mini_name": "ClarifyMini",  // None の場合は global 設定
            "field": "alert_threshold",
            "value": 65.0,
            "note": "高負荷時間帯に対応"
        }
    
    Returns:
        {
            "status": "ok",
            "message": "Policy updated"
        }
    """
    try:
        if not POLICY_PATH.exists():
            return {
                "status": "error",
                "error": f"Policy file not found: {POLICY_PATH}"
            }
        
        # ポリシーを読み込む
        with open(POLICY_PATH, "r", encoding="utf-8") as f:
            policy = json.load(f)
        
        # 更新対象を決定
        if req.mini_name:
            # Mini固有設定を更新
            if "mini_specific" not in policy:
                policy["mini_specific"] = {}
            if req.mini_name not in policy["mini_specific"]:
                policy["mini_specific"][req.mini_name] = {}
            
            policy["mini_specific"][req.mini_name][req.field] = req.value
            if req.note:
                policy["mini_specific"][req.mini_name]["note"] = req.note
        else:
            # グローバル設定を更新
            if "global" not in policy:
                policy["global"] = {}
            policy["global"][req.field] = req.value
        
        # ポリシーを保存
        with open(POLICY_PATH, "w", encoding="utf-8") as f:
            json.dump(policy, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[RecoveryAnalyzerMini] Policy updated: {req.mini_name or 'global'}.{req.field} = {req.value}")
        
        return {
            "status": "ok",
            "message": f"Policy updated: {req.mini_name or 'global'}.{req.field} = {req.value}",
            "path": str(POLICY_PATH)
        }
    except Exception as e:
        logger.error(f"[RecoveryAnalyzerMini] Failed to update policy: {e}")
        return {
            "status": "error",
            "error": str(e)
        }


@app.get("/analyzer/policy")
def get_policy() -> Dict[str, Any]:
    """
    現在のポリシー設定を取得する。
    
    Returns:
        {
            "status": "ok",
            "policy": {...}
        }
    """
    try:
        if not POLICY_PATH.exists():
            return {
                "status": "error",
                "error": f"Policy file not found: {POLICY_PATH}"
            }
        
        with open(POLICY_PATH, "r", encoding="utf-8") as f:
            policy = json.load(f)
        
        return {
            "status": "ok",
            "policy": policy,
            "path": str(POLICY_PATH)
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }


@app.post("/analyzer/recommend_action")
def recommend_action(
    mini: str = Body(..., description="Mini名"),
    error_code: str = Body(..., description="エラーコード"),
    context: Optional[Dict[str, Any]] = Body(None, description="追加コンテキスト")
) -> Dict[str, Any]:
    """
    過去の経験から最適な復旧アクションを推奨する。
    
    Request Body:
        {
            "mini": "ClarifyMini",
            "error_code": "PortConflict",
            "context": {"port": 8301}  // オプション
        }
    
    Returns:
        {
            "status": "ok",
            "recommendation": {
                "action": "restart_mini_service",
                "confidence": 0.95,
                "success_rate": 97.5,
                "total_tries": 40,
                "alternatives": [...],
                "reason": "..."
            }
        }
    """
    try:
        recommendation = _core.recommend_action(
            mini=mini,
            error_code=error_code,
            context=context
        )
        
        return {
            "status": "ok",
            "recommendation": recommendation
        }
    except Exception as e:
        logger.error(f"[RecoveryAnalyzerMini] Failed to recommend action: {e}")
        return {
            "status": "error",
            "error": str(e)
        }


@app.on_event("startup")
async def startup_handshake():
    """
    Mini 起動時に Hub が起動していることを確認し、NoStall に対してハンドシェイクを送信
    """
    # Hubが起動していることを確認
    hub_ready = ensure_hub_running()
    
    if not hub_ready:
        logger.warning(f"[MiniBoot] Failed to start Hub, continuing without registration")
        return
    
    # 自分のエンドポイントURLを構築
    mini_base_url = f"http://127.0.0.1:{MINI_PORT}"
    
    # hub_app.py の HandshakeRequest 形式に合わせる
    payload = {
        "mini_id": MINI_ID,
        "role": "recovery_analyzer",
        "depth": None,
        "module": "recovery_analyzer_mini",
        "host": "127.0.0.1",
        "port": MINI_PORT,
        "metadata": {
            "version": "1.0.0",
            "abilities": ["analyze", "recommend"],
            "endpoints": {
                "analyze": f"{mini_base_url}/analyzer/recommend_action",
                "health": f"{mini_base_url}/health"
            }
        }
    }
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{NO_STALL_BASE_URL}/hub/handshake",
                json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            
            # ログに登録結果を出力
            logger.info(f"[Mini Handshake] registered: mini_id={MINI_ID}, status={data.get('status')}")
    
    except Exception as e:
        logger.warning(f"[Mini Handshake] failed: {e}")
        # ハンドシェイク失敗は警告のみ（Mini は起動を続行）


def run(host: str = "127.0.0.1", port: int = 8330) -> None:
    """
    uvicorn から呼ぶ用:
    uvicorn no_stall.minis.recovery_analyzer_mini.service:app --host 127.0.0.1 --port 8330
    """
    import uvicorn
    
    uvicorn.run(
        "no_stall.minis.recovery_analyzer_mini.service:app",
        host=host,
        port=port,
        reload=False
    )


if __name__ == "__main__":
    run()

