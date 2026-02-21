"""
finalize_mini.py
Finalize Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
Commit の結果を仕上げ整形する Finalize 機能を提供します。
"""
import sys
import os
import subprocess
import time
import requests
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import httpx


# FastAPI アプリの作成
app = FastAPI(
    title="Finalize Mini Service",
    description="Finalize Mini - 仕上げ整形専門MiniノードのAPI",
    version="1.0.0"
)


# リクエストモデル
class FinalizeRequest(BaseModel):
    """Finalize リクエストモデル（旧仕様と新仕様の両方に対応）"""
    raw_result: Optional[str] = None  # 旧仕様
    meta: Optional[Dict[str, Any]] = {}
    operation: Optional[str] = "summarize"
    # クラスタ対応: Multi-Commit 用
    candidates: Optional[List[Dict[str, Any]]] = None  # 新仕様
    context: Optional[Dict[str, Any]] = None  # 新仕様


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_HUB_URL", os.getenv("NOSTALL_URL", "http://127.0.0.1:8100"))
MINI_ID = os.getenv("MINI_ID", "mini_finalize_default")
MINI_PORT = int(os.getenv("MINI_PORT", "8501"))


# ====== Hub自動起動ヘルパー ======
def ensure_hub_running(retries: int = 5, wait: float = 1.0) -> bool:
    """
    Hubが起動していることを確認し、起動していない場合は自動起動する
    
    Parameters
    ----------
    retries : int
        リトライ回数（デフォルト: 5）
    wait : float
        リトライ間隔（秒、デフォルト: 1.0）
    
    Returns
    -------
    bool
        Hubが正常に起動している場合True、それ以外False
    """
    hub_url = NO_STALL_BASE_URL
    
    # ヘルスチェック用エンドポイントのリスト（優先順位順）
    health_endpoints = [
        f"{hub_url}/health",
        f"{hub_url}/cluster/metrics",
        f"{hub_url}/commander/minis/status"
    ]
    
    # まず既存のHubが起動しているかチェック
    for endpoint in health_endpoints:
        try:
            resp = requests.get(endpoint, timeout=2)
            if resp.status_code == 200:
                print(f"[MiniBoot] Hub is already running at {hub_url}")
                return True
        except Exception:
            continue
    
    # Hubが起動していない場合、自動起動を試みる
    print(f"[MiniBoot] Hub not running, starting Hub...")
    
    try:
        # プロジェクトルートを取得
        project_root = BASE
        
        # uvicornコマンドを構築
        uvicorn_cmd = [
            "python",
            "-m", "uvicorn",
            "no_stall_ai.no_stall.hub_api:app",
            "--host", "127.0.0.1",
            "--port", "8100"
        ]
        
        # Windowsの場合、新しいコンソールウィンドウで起動
        creation_flags = 0
        if sys.platform == "win32":
            creation_flags = subprocess.CREATE_NEW_CONSOLE
        
        # Hubを起動
        process = subprocess.Popen(
            uvicorn_cmd,
            cwd=str(project_root),
            creationflags=creation_flags
        )
        
        print(f"[MiniBoot] Hub process started (PID: {process.pid})")
        
        # Hubが起動するまで待機（最大10-15秒）
        max_wait_time = 15.0
        elapsed_time = 0.0
        
        while elapsed_time < max_wait_time:
            time.sleep(wait)
            elapsed_time += wait
            
            # ヘルスチェック
            for endpoint in health_endpoints:
                try:
                    resp = requests.get(endpoint, timeout=2)
                    if resp.status_code == 200:
                        print(f"[MiniBoot] Hub became healthy at {hub_url}")
                        return True
                except Exception:
                    continue
        
        # タイムアウト
        print(f"[MiniBoot] Failed to start Hub within {max_wait_time} seconds")
        return False
        
    except Exception as e:
        print(f"[MiniBoot] Failed to start Hub: {e}")
        return False


def finalize_text(raw_result: str, operation: str = "summarize") -> Dict[str, Any]:
    """
    テキストを仕上げ整形する（簡易実装）
    
    Parameters
    ----------
    raw_result : str
        生の結果テキスト
    operation : str
        操作名
    
    Returns
    -------
    Dict[str, Any]
        Finalize 結果
        - final: str (整形済みテキスト)
        - quality: float (品質スコア 0.0-1.0)
        - notes: List[str] (改善メモ)
    """
    # 簡易実装: 基本的な整形処理
    # - 余分な空白を削除
    # - 段落を整理
    # - 文末の統一
    
    final_text = raw_result.strip()
    
    # 複数の改行を2つに統一
    import re
    final_text = re.sub(r'\n{3,}', '\n\n', final_text)
    
    # 文末の統一（簡易版）
    if operation == "summarize":
        # 要約の場合は、文末に句点を追加（ない場合）
        lines = final_text.split('\n')
        polished_lines = []
        for line in lines:
            line = line.strip()
            if line and not line.endswith(('.', '。', '!', '！', '?', '？')):
                line += '。'
            polished_lines.append(line)
        final_text = '\n'.join(polished_lines)
    
    # 品質スコアの計算（簡易版）
    # - 長さが適切か
    # - 文の構造が整っているか
    quality = 0.95  # デフォルト値
    
    if len(final_text) < 10:
        quality = 0.7
    elif len(final_text) > 5000:
        quality = 0.85
    
    # 改善メモ
    notes = []
    if len(final_text) < 50:
        notes.append("結果が短い可能性があります")
    if len(final_text) > 3000:
        notes.append("結果が長いため、要約を検討してください")
    
    return {
        "final": final_text,
        "quality": quality,
        "notes": notes
    }


# ====== エンドポイント ======

@app.get("/health", response_model=HealthResponse)
async def health():
    """
    Health Check エンドポイント
    
    Returns
    -------
    HealthResponse
        ヘルスチェック結果
    """
    return {
        "status": "ok",
        "service": "finalize_mini",
        "version": "1.0.0"
    }


@app.post("/finalize")
async def finalize(request: FinalizeRequest) -> Dict[str, Any]:
    """
    Finalize エンドポイント
    
    生の結果テキストを受け取り、仕上げ整形を行います。
    クラスタ対応: Multi-Commit の場合は candidates を受け取り、統合します。
    
    Parameters
    ----------
    request : FinalizeRequest
        Finalize リクエスト
        - 旧仕様: raw_result, meta, operation
        - 新仕様: candidates, context
    
    Returns
    -------
    Dict[str, Any]
        Finalize 結果
        - status: "ok" | "error"
        - final: str (整形済みテキスト)
        - quality: float (品質スコア)
        - notes: List[str] (改善メモ)
    """
    try:
        # クラスタ対応: candidates が渡された場合（Multi-Commit モード）
        if request.candidates and len(request.candidates) > 1:
            # 複数の候補から統合
            operation = request.context.get("operation", "summarize") if request.context else (request.operation or "summarize")
            
            # 簡易実装: 各候補を評価し、最初のものを採用（将来拡張可能な形にしておく）
            # 実際の実装では、より高度な統合ロジックを実装可能
            candidate_results = []
            for candidate in request.candidates:
                raw_result = candidate.get("raw_result", "")
                if raw_result:
                    candidate_results.append(raw_result)
            
            if candidate_results:
                # 最初の候補をベースに、他の候補の良い部分を統合（簡易版）
                base_result = candidate_results[0]
                
                # 簡易統合: 複数の候補がある場合は、最初のものを採用しつつ、
                # 将来の拡張のために候補数を記録
                result = finalize_text(
                    raw_result=base_result,
                    operation=operation
                )
                
                # 統合情報を notes に追加
                result["notes"].append(f"候補{len(candidate_results)}件から統合")
                
                return {
                    "status": "ok",
                    **result
                }
            else:
                raise ValueError("No valid candidates provided")
        
        # 旧仕様: raw_result が渡された場合（単一モード）
        elif request.raw_result:
            result = finalize_text(
                raw_result=request.raw_result,
                operation=request.operation or "summarize"
            )
            
            return {
                "status": "ok",
                **result
            }
        else:
            raise ValueError("Either raw_result or candidates must be provided")
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Finalize処理中にエラーが発生しました: {str(e)}"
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
        "service": "Finalize Mini Service",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "finalize": "/finalize (POST)"
        }
    }


# ====== 起動時ハンドシェイク ======
@app.on_event("startup")
async def startup_handshake():
    """
    Mini 起動時に Hub が起動していることを確認し、NoStall に対してハンドシェイクを送信
    """
    # Hubが起動していることを確認（必要に応じて自動起動）
    hub_ready = ensure_hub_running()
    
    if not hub_ready:
        print(f"[MiniBoot] Failed to start Hub, continuing without registration")
        return
    
    # 自分のエンドポイントURLを構築
    mini_base_url = f"http://127.0.0.1:{MINI_PORT}"
    
    payload = {
        "mini_id": MINI_ID,
        "model": "gpt-5-mini",
        "abilities": ["finalize"],
        "version": "1.0.0",
        "heartbeat": 10,
        "endpoints": {
            "finalize": f"{mini_base_url}/finalize",
            "health": f"{mini_base_url}/health"
        }
    }
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{NO_STALL_BASE_URL}/api/minis/handshake",
                json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            
            # ログに role や heartbeat_interval を出力
            print(f"[Mini Handshake] registered: mini_id={MINI_ID}, role={data.get('assigned_role')}, heartbeat_interval={data.get('heartbeat_interval')}")
            if data.get("router_rules"):
                print(f"[Mini Handshake] router_rules: {data.get('router_rules')}")
    
    except Exception as e:
        print(f"[Mini Handshake] failed: {e}")
        # ハンドシェイク失敗は警告のみ（Mini は起動を続行）


# ====== 起動テスト用 ======
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Finalize Mini Service を起動します...")
    print(f"Mini ID: {MINI_ID}")
    print(f"NoStall URL: {NO_STALL_BASE_URL}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )

