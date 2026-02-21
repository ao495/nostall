"""
mini_scout_001.py
Scout Mini Service - FastAPI アプリケーション

探索・検証専用のScout Mini
- 常に初期案をランダム生成
- 新しい探索ルートを提案
- 成功すれば"Elite"に昇格
"""

import sys
import os
import threading
import time
import requests
import json
import random
from pathlib import Path
from typing import Optional, List, Dict, Any

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# FastAPI アプリの作成
app = FastAPI(
    title="Scout Mini Service",
    description="Scout Mini - 探索・検証専門MiniノードのAPI",
    version="1.0.0"
)

# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_URL", "http://127.0.0.1:8100")
MINI_ID = os.getenv("MINI_ID", "mini_scout_001")
MINI_PORT = int(os.getenv("MINI_PORT", "8110"))
HUB_URL = "http://127.0.0.1:8100"

# ====== Scout設定 ======
SCOUT_CONFIG = {
    "heuristic_weight": 0.5,  # 低め（探索重視）
    "retry_count": 1,  # 少なめ（速攻）
    "timeout_ms": 3000,  # 短め
    "probing_frequency": 5,  # 高め（頻繁に探索）
    "random_exploration_rate": 0.3,  # 30%の確率でランダム探索
    "elite_promotion_threshold": 0.8,  # 成功率80%でエリート昇格
}

# 成功履歴（エリート昇格判定用）
success_history: List[bool] = []


# ====== Heartbeat Loop ======
def heartbeat_loop(mini_id: str):
    """Hub に heartbeat を送信するループ"""
    while True:
        try:
            requests.post(f"{HUB_URL}/api/minis/heartbeat", json={"mini_id": mini_id}, timeout=3)
        except Exception as e:
            print(f"[Heartbeat ERROR] {e}")
        time.sleep(10)  # 10秒ごと


# ====== リクエストモデル ======
class ScoutRequest(BaseModel):
    """Scout リクエストモデル"""
    task: str
    params: Dict[str, Any] = {}
    exploration_mode: Optional[str] = "random"  # "random" | "systematic" | "hybrid"


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str
    scout_config: Dict[str, Any]
    success_rate: float


# ====== Scout機能 ======
def scout_explore(task: str, params: Dict[str, Any], mode: str = "random") -> Dict[str, Any]:
    """
    探索・検証処理
    
    Parameters
    ----------
    task : str
        タスク名
    params : Dict[str, Any]
        パラメータ
    mode : str
        探索モード（"random" | "systematic" | "hybrid"）
    
    Returns
    -------
    Dict[str, Any]
        探索結果
    """
    # ランダム探索モード
    if mode == "random" or random.random() < SCOUT_CONFIG["random_exploration_rate"]:
        # ランダムな探索パターンを生成
        exploration_patterns = [
            "fast_path",
            "alternative_approach",
            "parallel_execution",
            "cached_result",
            "optimized_algorithm",
        ]
        pattern = random.choice(exploration_patterns)
        
        return {
            "status": "ok",
            "exploration_mode": "random",
            "pattern": pattern,
            "suggestions": [
                f"Try {pattern} approach",
                f"Consider parallel execution",
                f"Use cached results if available",
            ],
            "confidence": random.uniform(0.6, 0.9),
        }
    
    # 系統的探索モード
    elif mode == "systematic":
        # 系統的な探索パターン
        return {
            "status": "ok",
            "exploration_mode": "systematic",
            "pattern": "systematic_search",
            "suggestions": [
                "Systematic exploration of solution space",
                "Incremental refinement approach",
            ],
            "confidence": 0.8,
        }
    
    # ハイブリッドモード
    else:
        # ランダムと系統的の組み合わせ
        return {
            "status": "ok",
            "exploration_mode": "hybrid",
            "pattern": "hybrid_exploration",
            "suggestions": [
                "Combine random and systematic approaches",
                "Use adaptive exploration strategy",
            ],
            "confidence": 0.85,
        }


def check_elite_promotion() -> bool:
    """
    エリート昇格判定
    
    Returns
    -------
    bool
        エリート昇格条件を満たしている場合True
    """
    if len(success_history) < 10:
        return False
    
    recent_successes = success_history[-20:]  # 直近20件
    success_rate = sum(recent_successes) / len(recent_successes)
    
    return success_rate >= SCOUT_CONFIG["elite_promotion_threshold"]


# ====== APIエンドポイント ======
@app.post("/scout/explore")
async def scout_explore_endpoint(request: ScoutRequest) -> Dict[str, Any]:
    """
    Scout探索エンドポイント
    
    新しい探索ルートを提案します。
    """
    try:
        result = scout_explore(
            request.task,
            request.params,
            request.exploration_mode or "random"
        )
        
        # 成功履歴に追加
        success_history.append(result.get("status") == "ok")
        if len(success_history) > 100:
            success_history.pop(0)  # 古い履歴を削除
        
        # エリート昇格判定
        is_elite = check_elite_promotion()
        if is_elite:
            result["elite_status"] = "promoted"
            result["message"] = "Scout has been promoted to Elite status!"
        
        return result
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Scout探索中にエラーが発生しました: {str(e)}"
        )


@app.get("/health")
async def health() -> HealthResponse:
    """ヘルスチェックエンドポイント"""
    success_rate = sum(success_history) / len(success_history) if success_history else 0.0
    
    return HealthResponse(
        status="ok",
        service="Scout Mini Service",
        version="1.0.0",
        scout_config=SCOUT_CONFIG,
        success_rate=success_rate
    )


@app.get("/")
async def root():
    """ルートエンドポイント"""
    success_rate = sum(success_history) / len(success_history) if success_history else 0.0
    is_elite = check_elite_promotion()
    
    return {
        "service": "Scout Mini Service",
        "version": "1.0.0",
        "mini_id": MINI_ID,
        "scout_config": SCOUT_CONFIG,
        "success_rate": success_rate,
        "elite_status": "elite" if is_elite else "normal",
        "endpoints": {
            "health": "/health",
            "scout": "/scout/explore (POST)"
        }
    }


# ====== 起動時ハンドシェイク ======
@app.on_event("startup")
async def startup_handshake():
    """Mini 起動時に NoStall に対してハンドシェイクを送信"""
    mini_base_url = f"http://127.0.0.1:{MINI_PORT}"
    
    payload = {
        "mini_id": MINI_ID,
        "model": "scout",
        "abilities": ["scout", "explore", "verify"],
        "version": "1.0.0",
        "heartbeat": 10,
        "endpoints": {
            "scout": f"{mini_base_url}/scout/explore",
            "health": f"{mini_base_url}/health"
        }
    }
    
    try:
        response = requests.post(
            f"{NO_STALL_BASE_URL}/api/minis/handshake",
            json=payload,
            timeout=5
        )
        if response.status_code == 200:
            print(f"[Scout Mini Handshake] registered: mini_id={MINI_ID}, role=scout")
        else:
            # フォールバック: 新しいAPIを試す
            try:
                response2 = requests.post(
                    f"{NO_STALL_BASE_URL}/hub/handshake",
                    json=payload,
                    timeout=5
                )
                if response2.status_code == 200:
                    print(f"[Scout Mini Handshake] registered (new API): mini_id={MINI_ID}, role=scout")
            except Exception as e2:
                print(f"[Scout Mini Handshake] failed: {e2}")
                print(f"[Scout Mini Handshake] First error: {e}")
    except Exception as e:
        print(f"[Scout Mini Handshake] failed: {e}")
    
    # ハートビートループを開始
    heartbeat_thread = threading.Thread(target=heartbeat_loop, args=(MINI_ID,), daemon=True)
    heartbeat_thread.start()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=MINI_PORT)












