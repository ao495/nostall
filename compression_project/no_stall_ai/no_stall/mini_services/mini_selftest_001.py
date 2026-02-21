"""
mini_selftest_001.py
SelfTest Mini Service - FastAPI アプリケーション

NoStallクラスタの完全自動テスト + 自動復旧 + Webhook通知を提供
"""
import sys
import os
import json
import threading
import time
import requests
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx

# SelfTest関連モジュールのインポート
try:
    from no_stall_ai.no_stall.selftest.test_executor import TestExecutor
    from no_stall_ai.no_stall.selftest.recovery_actions import RecoveryActions
    from no_stall_ai.no_stall.selftest.webhook_notifier import WebhookNotifier
    SELFTEST_MODULES_AVAILABLE = True
except ImportError as e:
    SELFTEST_MODULES_AVAILABLE = False
    print(f"[SelfTest] Failed to import selftest modules: {e}")

# FastAPI アプリの作成
app = FastAPI(
    title="SelfTest Mini Service",
    description="SelfTest Mini - クラスタ自動テスト・復旧・通知",
    version="1.0.0"
)

# ====== 環境変数 ======
HUB_URL = os.getenv("HUB_URL", "http://127.0.0.1:8100")
COMMANDER_URL = os.getenv("COMMANDER_URL", "http://127.0.0.1:8200")
MINI_ID = os.getenv("MINI_ID", "mini_selftest_001")
MINI_PORT = int(os.getenv("PORT", "8312"))

# ====== グローバルインスタンス ======
test_executor = None
recovery_actions = None
webhook_notifier = None

if SELFTEST_MODULES_AVAILABLE:
    try:
        test_executor = TestExecutor(commander_url=COMMANDER_URL, hub_url=HUB_URL)
        recovery_actions = RecoveryActions(hub_url=HUB_URL)
        webhook_notifier = WebhookNotifier()
    except Exception as e:
        print(f"[SelfTest] Failed to initialize modules: {e}")

# ====== リクエストモデル ======
class SelfTestRequest(BaseModel):
    """SelfTest実行リクエスト"""
    auto_recover: bool = True
    send_webhook: bool = False
    webhook_url: Optional[str] = None


class SelfTestResponse(BaseModel):
    """SelfTest実行レスポンス"""
    status: str  # "ok" | "warning" | "error"
    commander: str
    hub: str
    clarify: Dict[str, int]
    commit: Dict[str, int]
    context_injection: str
    multi_depth: str
    drift_score: Optional[float]
    warnings: List[str]
    errors: List[str]
    timestamp: str


# ====== Heartbeat Loop ======
def heartbeat_loop(mini_id: str):
    """Hub に heartbeat を送信するループ"""
    while True:
        try:
            requests.post(f"{HUB_URL}/hub/heartbeat", json={"mini_id": mini_id}, timeout=3)
        except Exception:
            try:
                requests.post(f"{HUB_URL}/api/minis/heartbeat", json={"mini_id": mini_id}, timeout=3)
            except Exception as e:
                print(f"[Heartbeat ERROR] {e}")
        time.sleep(10)  # 10秒ごと


# ====== エンドポイント ======

@app.get("/health")
async def health():
    """Health Check エンドポイント"""
    return {
        "status": "ok",
        "service": MINI_ID,
        "role": "selftest",
        "version": "1.0.0",
        "modules_available": SELFTEST_MODULES_AVAILABLE
    }


@app.post("/selftest/run", response_model=SelfTestResponse)
async def run_selftest(request: SelfTestRequest = SelfTestRequest()):
    """
    SelfTest実行エンドポイント
    
    クラスタ全体のテストを実行し、問題があれば自動復旧・通知を行う
    """
    if not SELFTEST_MODULES_AVAILABLE or not test_executor:
        raise HTTPException(
            status_code=500,
            detail="SelfTest modules not available"
        )
    
    try:
        # テスト実行
        test_result = await test_executor.run_all_tests()
        
        # 自動復旧（必要に応じて）
        if request.auto_recover and test_result.get("status") != "ok":
            recovery_result = await recovery_actions.auto_recover(test_result)
            test_result["recovery"] = recovery_result
        
        # Webhook通知（必要に応じて）
        if request.send_webhook:
            webhook_url = request.webhook_url or os.getenv("WEBHOOK_URL")
            if webhook_url:
                await webhook_notifier.send(test_result, webhook_url)
        
        # レスポンス構築
        return SelfTestResponse(
            status=test_result.get("status", "error"),
            commander=test_result.get("commander", "unknown"),
            hub=test_result.get("hub", "unknown"),
            clarify=test_result.get("clarify", {"ok": 0, "fail": 0}),
            commit=test_result.get("commit", {"ok": 0, "fail": 0}),
            context_injection=test_result.get("context_injection", "unknown"),
            multi_depth=test_result.get("multi_depth", "unknown"),
            drift_score=test_result.get("drift_score"),
            warnings=test_result.get("warnings", []),
            errors=test_result.get("errors", []),
            timestamp=datetime.now().isoformat()
        )
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"SelfTest execution failed: {str(e)}"
        )


@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "service": "SelfTest Mini Service",
        "version": "1.0.0",
        "mini_id": MINI_ID,
        "endpoints": {
            "health": "/health",
            "run_selftest": "/selftest/run (POST)"
        }
    }


# ====== 起動時ハンドシェイク ======
@app.on_event("startup")
async def startup_handshake():
    """Mini 起動時に NoStall Hub に対してハンドシェイクを送信"""
    mini_base_url = f"http://127.0.0.1:{MINI_PORT}"
    
    # profile.jsonからroleとdepth情報を読み込む
    role = "selftest"
    depth = 0
    try:
        base_dir = Path(__file__).resolve().parents[3]  # compression_project
        profile_path = base_dir / "no_stall_ai" / "no_stall" / "minis" / MINI_ID / "profile.json"
        if profile_path.exists():
            with open(profile_path, "r", encoding="utf-8") as f:
                profile = json.load(f)
                role = profile.get("role", "selftest")
                depth = profile.get("depth", 0)
                print(f"[Handshake] Loaded role={role}, depth={depth} from profile.json")
    except Exception as e:
        print(f"[Handshake] Failed to load profile.json: {e}")
    
    # 新しいHub形式のhandshake
    payload = {
        "mini_id": MINI_ID,
        "role": role,
        "depth": depth,
        "module": "no_stall_ai.no_stall.mini_services.mini_selftest_001:app",
        "host": "127.0.0.1",
        "port": MINI_PORT,
        "metadata": {
            "abilities": ["cluster_test", "auto_repair", "webhook_notify"],
            "endpoints": {
                "selftest": f"{mini_base_url}/selftest/run",
                "health": f"{mini_base_url}/health"
            }
        }
    }
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{HUB_URL}/hub/handshake",
                json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            print(f"[Mini Handshake] registered: mini_id={MINI_ID}, role={role}, depth={depth}")
    except Exception as e:
        # フォールバック: 旧Hub APIを試す
        try:
            old_payload = {
                "mini_id": MINI_ID,
                "model": "gpt-5-mini",
                "abilities": ["cluster_test", "auto_repair", "webhook_notify"],
                "version": "1.0.0",
                "heartbeat": 10,
                "depth": depth,
                "endpoints": {
                    "selftest": f"{mini_base_url}/selftest/run",
                    "health": f"{mini_base_url}/health"
                }
            }
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{HUB_URL}/api/minis/handshake",
                    json=old_payload
                )
                resp.raise_for_status()
                data = resp.json()
                print(f"[Mini Handshake] registered (old API): mini_id={MINI_ID}")
        except Exception as e2:
            print(f"[Mini Handshake] failed: {e2}")
    
    # Heartbeat loop を開始
    threading.Thread(target=heartbeat_loop, args=(MINI_ID,), daemon=True).start()
    print(f"[Heartbeat] Started heartbeat loop for {MINI_ID}")


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("SelfTest Mini Service を起動します...")
    print(f"Mini ID: {MINI_ID}")
    print(f"Hub URL: {HUB_URL}")
    print(f"Commander URL: {COMMANDER_URL}")
    print(f"Port: {MINI_PORT}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )














