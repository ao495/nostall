"""
mini_clarify_001.py
Clarify Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
Clarify 機能を提供します。
"""
import sys
import os
import threading
import time
import requests
import json
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import httpx

# Context Injector のインポート（意味の安定炉）
try:
    from no_stall_ai.no_stall.context_injector import ContextBundle, inject_hint
    CONTEXT_INJECTOR_AVAILABLE = True
except ImportError:
    CONTEXT_INJECTOR_AVAILABLE = False
    print("[ClarifyMini] context_injector not available, running without context injection")


# FastAPI アプリの作成
app = FastAPI(
    title="Clarify Mini Service",
    description="Clarify Mini - 質問専門MiniノードのAPI",
    version="1.0.0"
)


# リクエストモデル
class ClarifyRequest(BaseModel):
    """Clarify リクエストモデル"""
    text: str
    operation: Optional[str] = "summarize"
    context: Optional[Dict[str, Any]] = None  # Context bundle（意味の安定炉）
    mode: Optional[str] = None  # "projection" モード（Multi-Clarify Drift Regularizer用）


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_URL", "http://127.0.0.1:8100")
MINI_ID = os.getenv("MINI_ID", "mini_clarify_001")
MINI_PORT = int(os.getenv("MINI_PORT", "8101"))
HUB_URL = "http://127.0.0.1:8100"


# ====== Heartbeat Loop ======
def heartbeat_loop(mini_id: str):
    """Hub に heartbeat を送信するループ（fail-safe: タイムアウト設定で固まり防止）"""
    while True:
        try:
            requests.post(f"{HUB_URL}/api/minis/heartbeat", json={"mini_id": mini_id}, timeout=3)
        except Exception as e:
            print(f"[Heartbeat ERROR] {e}")
        time.sleep(10)  # 10秒ごと


def clarify_text(text: str, operation: str = "summarize", context: Optional[Dict[str, Any]] = None, mode: Optional[str] = None) -> Dict[str, Any]:
    """
    テキストをClarify処理する（簡易実装 + Input Injection対応 + Projectionモード対応）
    
    Parameters
    ----------
    text : str
        入力テキスト
    operation : str
        操作名
    context : Optional[Dict[str, Any]]
        Context bundle（意味の安定炉）
    mode : Optional[str]
        モード（"projection" の場合は投影モード）
    
    Returns
    -------
    Dict[str, Any]
        Clarify 結果
        - clarify_needed: bool (質問が必要か)
        - questions: List[str] (質問リスト)
        - clarified_text: str (Clarify後のテキスト)
        - projection_text: str (projectionモードの場合)
    """
    # Projection モード: この依頼でユーザーがやりたいことを1〜2行で説明
    if mode == "projection":
        # Context bundleから intent と constraints を取得
        intent_text = ""
        constraints_text = ""
        
        if CONTEXT_INJECTOR_AVAILABLE and context:
            try:
                bundle = ContextBundle(**context)
                intent_text = bundle.intent or ""
                constraints_text = ", ".join(bundle.constraints) if bundle.constraints else ""
            except Exception as e:
                print(f"[ClarifyProjection] Failed to parse context: {e}")
        
        # 簡易実装: intent と constraints をまとめた1〜2行のテキストを生成
        projection_parts = []
        if intent_text:
            projection_parts.append(f"目的: {intent_text}")
        if constraints_text:
            projection_parts.append(f"制約: {constraints_text}")
        
        if projection_parts:
            projection_text = " | ".join(projection_parts)
        else:
            # フォールバック: テキストから簡易的に抽出
            projection_text = f"この依頼は「{text[:50]}...」を処理することです。"
        
        return {
            "clarify_needed": False,
            "questions": [],
            "clarified_text": text,
            "projection_text": projection_text,
            "used_context": bool(context)
        }
    
    # 通常の Clarify モード
    # Input Injection: contextがあればinject_hintを先頭に付ける（Clarify用の短縮版）
    context_hint = ""
    if CONTEXT_INJECTOR_AVAILABLE and context:
        try:
            bundle = ContextBundle(**context)
            # Clarify 用の短縮版ヒントを使用
            context_hint = inject_hint(bundle, mode="clarify")
            print(f"[Clarify] Using context injection: intent={bundle.intent}")
        except Exception as e:
            print(f"[Clarify] Failed to use context injection: {e}")
            context_hint = ""
    
    # 簡易実装: 曖昧な表現があれば質問を返す
    ambiguous_words = ["もっと", "いい感じ", "それ", "あれ", "全部", "すべて"]
    needs_clarification = any(word in text for word in ambiguous_words) or len(text) < 20
    
    # Clarify の役割は「整形」であって「回答」ではない
    # clarified_text はユーザー入力を整形したもの（ヒントは含めない）
    # ヒントは context_hint フィールドとして別途返す（将来のLLM呼び出し時に使用）
    clarified_text = text  # ユーザー入力をそのまま返す（簡易実装）
    
    if needs_clarification:
        return {
            "clarify_needed": True,
            "questions": [
                "対象範囲をより具体的に教えてください。",
                "最終的な目的やゴールを教えてください。"
            ],
            "clarified_text": clarified_text,
            "used_context": bool(context_hint),
            "context_hint": context_hint if context_hint else None  # ヒントは別フィールドとして返す
        }
    else:
        return {
            "clarify_needed": False,
            "questions": [],
            "clarified_text": clarified_text,
            "used_context": bool(context_hint),
            "context_hint": context_hint if context_hint else None  # ヒントは別フィールドとして返す
        }


# ====== エンドポイント ======

@app.get("/health")
async def health():
    """
    Health Check エンドポイント
    
    Returns
    -------
    Dict[str, Any]
        ヘルスチェック結果
    """
    return {
        "status": "ok",
        "service": MINI_ID,
        "role": "clarification_specialist",
        "version": "1.0.0"
    }


@app.post("/clarify")
async def clarify(request: ClarifyRequest) -> Dict[str, Any]:
    """
    Clarify エンドポイント
    
    テキストを受け取り、Clarify処理を行います。
    
    Parameters
    ----------
    request : ClarifyRequest
        Clarify リクエスト（text, operation）
    
    Returns
    -------
    Dict[str, Any]
        Clarify 結果
        - status: "ok" | "error"
        - clarify_needed: bool
        - questions: List[str]
    """
    try:
        result = clarify_text(
            text=request.text,
            operation=request.operation or "summarize",
            context=request.context,
            mode=request.mode
        )
        
        return {
            "status": "ok",
            **result
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Clarify処理中にエラーが発生しました: {str(e)}"
        )


@app.get("/")
async def root():
    """
    ルートエンドポイント
    
    Returns
    -------
    Dict[str, str]
        サービス情報
    """
    return {
        "service": "Clarify Mini Service",
        "version": "1.0.0",
        "mini_id": MINI_ID,
        "endpoints": {
            "health": "/health",
            "clarify": "/clarify (POST)"
        }
    }


# ====== 起動時ハンドシェイク ======
@app.on_event("startup")
async def startup_handshake():
    """
    Mini 起動時に NoStall に対してハンドシェイクを送信
    STEP2: depth情報をprofile.jsonから読み込んで送信
    """
    mini_base_url = f"http://127.0.0.1:{MINI_PORT}"
    
    # profile.jsonからdepth情報を読み込む
    depth = None
    try:
        # Mini IDからprofile.jsonのパスを推定
        # MINI_IDが"mini_clarify_precise"の場合、minis/mini_clarify_precise/profile.json
        base_dir = Path(__file__).resolve().parents[3]  # compression_project
        profile_path = base_dir / "no_stall_ai" / "no_stall" / "minis" / MINI_ID / "profile.json"
        
        if profile_path.exists():
            with open(profile_path, "r", encoding="utf-8") as f:
                profile = json.load(f)
                depth = profile.get("depth")
                print(f"[Handshake] Loaded depth={depth} from profile.json")
    except Exception as e:
        print(f"[Handshake] Failed to load depth from profile.json: {e}")
    
    # 新しいHub（hub_app.py）に対応
    # profile.jsonからroleも取得
    role = "clarify"  # デフォルト
    try:
        base_dir = Path(__file__).resolve().parents[3]  # compression_project
        profile_path = base_dir / "no_stall_ai" / "no_stall" / "minis" / MINI_ID / "profile.json"
        if profile_path.exists():
            with open(profile_path, "r", encoding="utf-8") as f:
                profile = json.load(f)
                role = profile.get("role", "clarify")
    except Exception:
        pass
    
    # 新しいHub形式のhandshake
    payload = {
        "mini_id": MINI_ID,
        "role": role,
        "depth": depth,
        "module": "no_stall_ai.no_stall.mini_services.mini_clarify_001:app",
        "host": "127.0.0.1",
        "port": MINI_PORT,
        "metadata": {
            "abilities": ["clarify"],
            "endpoints": {
                "clarify": f"{mini_base_url}/clarify",
                "health": f"{mini_base_url}/health"
            }
        }
    }
    
    # Hub API (hub_api.py) を使用（実際に起動しているのはこちら）
    # まず旧APIを試す（hub_api.pyはこちらを使用）
    try:
        old_payload = {
            "mini_id": MINI_ID,
            "model": "gpt-5-mini",
            "abilities": ["clarify"],
            "version": "1.0.0",
            "heartbeat": 10,
            "depth": depth,
            "endpoints": {
                "clarify": f"{mini_base_url}/clarify",
                "health": f"{mini_base_url}/health"
            }
        }
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{NO_STALL_BASE_URL}/api/minis/handshake",
                json=old_payload
            )
            resp.raise_for_status()
            data = resp.json()
            print(f"[Mini Handshake] registered: mini_id={MINI_ID}, role={role}, depth={depth}")
    except Exception as e:
        # フォールバック: 新しいHubのエンドポイントを試す（hub_app.pyの場合）
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.post(
                    f"{NO_STALL_BASE_URL}/hub/handshake",
                    json=payload
                )
                resp.raise_for_status()
                data = resp.json()
                print(f"[Mini Handshake] registered (new API): mini_id={MINI_ID}, role={role}, depth={depth}")
        except Exception as e2:
            print(f"[Mini Handshake] failed: {e2}")
            print(f"[Mini Handshake] First error: {e}")
    
    # Heartbeat loop を開始
    threading.Thread(target=heartbeat_loop, args=(MINI_ID,), daemon=True).start()
    print(f"[Heartbeat] Started heartbeat loop for {MINI_ID}")


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Clarify Mini Service を起動します...")
    print(f"Mini ID: {MINI_ID}")
    print(f"NoStall URL: {NO_STALL_BASE_URL}")
    print(f"Port: {MINI_PORT}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )
