"""
make_minis.py
NoStall Mini Auto-Generator CLI

複数のMiniノードを自動生成し、起動スクリプトを作成、自動ハンドシェイクを実行します。
"""
import argparse
import os
import sys
import json
import time
import subprocess
import requests
from pathlib import Path
from typing import Dict, Any, Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent.parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# 設定
HUB_URL = "http://127.0.0.1:8100"
DEFAULT_START_PORT = 8011
DEFAULT_MODEL = "gpt-5-mini"
DEFAULT_ROLE = "commit"

# ディレクトリパス
MINI_SERVICES_DIR = Path(__file__).parent / "mini_services"
SCRIPTS_DIR = BASE / "scripts"
LOGS_DIR = Path(__file__).parent / "logs"


def ensure_directories():
    """必要なディレクトリを作成"""
    MINI_SERVICES_DIR.mkdir(parents=True, exist_ok=True)
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)


def generate_mini_id(role: str, index: int) -> str:
    """
    Mini IDを生成
    
    Parameters
    ----------
    role : str
        ロール（commit/clarify/finalize）
    index : int
        インデックス（1始まり）
    
    Returns
    -------
    str
        Mini ID（例: mini_commit_001）
    """
    return f"mini_{role}_{index:03d}"


def generate_mini_file(mini_id: str, role: str, port: int, model: str) -> str:
    """
    Mini Pythonファイルを生成
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    role : str
        ロール（commit/clarify/finalize）
    port : int
        ポート番号
    model : str
        モデル名
    
    Returns
    -------
    str
        生成されたPythonコード
    """
    # エンドポイント名を決定
    endpoint_name = role
    
    # リクエストモデル名を決定
    request_model_name = f"{role.capitalize()}Request"
    
    # テンプレート: Commit Mini
    if role == "commit":
        template = f'''"""
{mini_id}.py
{role.capitalize()} Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
{role.capitalize()} 機能を提供します。
"""
import sys
import os
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import httpx


# FastAPI アプリの作成
app = FastAPI(
    title="{role.capitalize()} Mini Service",
    description="{role.capitalize()} Mini - {role.capitalize()}専門MiniノードのAPI",
    version="1.0.0"
)


# リクエストモデル
class {request_model_name}(BaseModel):
    """{role.capitalize()} リクエストモデル"""
    text: str
    operation: Optional[str] = "summarize"


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_URL", "http://127.0.0.1:8100")
MINI_ID = os.getenv("MINI_ID", "{mini_id}")
MINI_PORT = int(os.getenv("MINI_PORT", "{port}"))


def {role}_text(text: str, operation: str = "summarize") -> Dict[str, Any]:
    """
    テキストを{role}処理する（簡易実装）
    
    Parameters
    ----------
    text : str
        入力テキスト
    operation : str
        操作名
    
    Returns
    -------
    Dict[str, Any]
        {role.capitalize()} 結果
        - result: str (処理結果)
        - meta: dict (メタ情報)
    """
    # 簡易実装: 基本的な処理
    # 実際の実装では、LLM API呼び出しなどを実装
    
    result_text = text.strip()
    
    # 簡易処理（実際にはLLM APIを呼び出す）
    if operation == "summarize":
        # 要約の簡易実装
        lines = result_text.split('\\n')
        if len(lines) > 3:
            result_text = '\\n'.join(lines[:3]) + "\\n..."
    
    return {{
        "result": result_text,
        "meta": {{
            "operation": operation,
            "length": len(result_text),
            "mini_id": MINI_ID
        }}
    }}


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
    return {{
        "status": "ok",
        "service": "{mini_id}",
        "version": "1.0.0"
    }}


@app.post("/{endpoint_name}")
async def {role}(request: {request_model_name}) -> Dict[str, Any]:
    """
    {role.capitalize()} エンドポイント
    
    テキストを受け取り、{role}処理を行います。
    
    Parameters
    ----------
    request : {request_model_name}
        {role.capitalize()} リクエスト（text, operation）
    
    Returns
    -------
    Dict[str, Any]
        {role.capitalize()} 結果
        - status: "ok" | "error"
        - result: str (処理結果)
        - meta: dict (メタ情報)
    """
    try:
        result = {role}_text(
            text=request.text,
            operation=request.operation or "summarize"
        )
        
        return {{
            "status": "ok",
            **result
        }}
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"{role.capitalize()}処理中にエラーが発生しました: {{str(e)}}"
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
    return {{
        "service": "{role.capitalize()} Mini Service",
        "version": "1.0.0",
        "mini_id": MINI_ID,
        "endpoints": {{
            "health": "/health",
            "{endpoint_name}": "/{endpoint_name} (POST)"
        }}
    }}


# ====== 起動時ハンドシェイク ======
@app.on_event("startup")
async def startup_handshake():
    """
    Mini 起動時に NoStall に対してハンドシェイクを送信
    """
    # 自分のエンドポイントURLを構築
    mini_base_url = f"http://127.0.0.1:{{MINI_PORT}}"
    
    payload = {{
        "mini_id": MINI_ID,
        "model": "{model}",
        "abilities": ["{role}"],
        "version": "1.0.0",
        "heartbeat": 10,
        "endpoints": {{
            "{endpoint_name}": f"{{mini_base_url}}/{endpoint_name}",
            "health": f"{{mini_base_url}}/health"
        }}
    }}
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{{NO_STALL_BASE_URL}}/api/minis/handshake",
                json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            
            # ログに role や heartbeat_interval を出力
            print(f"[Mini Handshake] registered: mini_id={{MINI_ID}}, role={{data.get('assigned_role')}}, heartbeat_interval={{data.get('heartbeat_interval')}}")
            if data.get("router_rules"):
                print(f"[Mini Handshake] router_rules: {{data.get('router_rules')}}")
    
    except Exception as e:
        print(f"[Mini Handshake] failed: {{e}}")
        # ハンドシェイク失敗は警告のみ（Mini は起動を続行）


# ====== 起動テスト用 ======
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("{role.capitalize()} Mini Service を起動します...")
    print(f"Mini ID: {{MINI_ID}}")
    print(f"NoStall URL: {{NO_STALL_BASE_URL}}")
    print(f"Port: {{MINI_PORT}}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )
'''
    
    # Clarify Mini用テンプレート
    elif role == "clarify":
        template = f'''"""
{mini_id}.py
Clarify Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
Clarify 機能を提供します。
"""
import sys
import os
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
    title="Clarify Mini Service",
    description="Clarify Mini - 質問専門MiniノードのAPI",
    version="1.0.0"
)


# リクエストモデル
class ClarifyRequest(BaseModel):
    """Clarify リクエストモデル"""
    text: str
    operation: Optional[str] = "summarize"


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_URL", "http://127.0.0.1:8100")
MINI_ID = os.getenv("MINI_ID", "{mini_id}")
MINI_PORT = int(os.getenv("MINI_PORT", "{port}"))


def clarify_text(text: str, operation: str = "summarize") -> Dict[str, Any]:
    """
    テキストをClarify処理する（簡易実装）
    
    Parameters
    ----------
    text : str
        入力テキスト
    operation : str
        操作名
    
    Returns
    -------
    Dict[str, Any]
        Clarify 結果
        - clarify_needed: bool (質問が必要か)
        - questions: List[str] (質問リスト)
    """
    # 簡易実装: 曖昧な表現があれば質問を返す
    ambiguous_words = ["もっと", "いい感じ", "それ", "あれ", "全部", "すべて"]
    needs_clarification = any(word in text for word in ambiguous_words) or len(text) < 20
    
    if needs_clarification:
        return {{
            "clarify_needed": True,
            "questions": [
                "対象範囲をより具体的に教えてください。",
                "最終的な目的やゴールを教えてください。"
            ]
        }}
    else:
        return {{
            "clarify_needed": False,
            "questions": []
        }}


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
    return {{
        "status": "ok",
        "service": "{mini_id}",
        "version": "1.0.0"
    }}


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
            operation=request.operation or "summarize"
        )
        
        return {{
            "status": "ok",
            **result
        }}
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Clarify処理中にエラーが発生しました: {{str(e)}}"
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
    return {{
        "service": "Clarify Mini Service",
        "version": "1.0.0",
        "mini_id": MINI_ID,
        "endpoints": {{
            "health": "/health",
            "clarify": "/clarify (POST)"
        }}
    }}


# ====== 起動時ハンドシェイク ======
@app.on_event("startup")
async def startup_handshake():
    """
    Mini 起動時に NoStall に対してハンドシェイクを送信
    """
    mini_base_url = f"http://127.0.0.1:{{MINI_PORT}}"
    
    payload = {{
        "mini_id": MINI_ID,
        "model": "{model}",
        "abilities": ["clarify"],
        "version": "1.0.0",
        "heartbeat": 10,
        "endpoints": {{
            "clarify": f"{{mini_base_url}}/clarify",
            "health": f"{{mini_base_url}}/health"
        }}
    }}
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{{NO_STALL_BASE_URL}}/api/minis/handshake",
                json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            print(f"[Mini Handshake] registered: mini_id={{MINI_ID}}, role={{data.get('assigned_role')}}, heartbeat_interval={{data.get('heartbeat_interval')}}")
    except Exception as e:
        print(f"[Mini Handshake] failed: {{e}}")


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Clarify Mini Service を起動します...")
    print(f"Mini ID: {{MINI_ID}}")
    print(f"NoStall URL: {{NO_STALL_BASE_URL}}")
    print(f"Port: {{MINI_PORT}}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )
'''
    
    # Finalize Mini用テンプレート
    elif role == "finalize":
        template = f'''"""
{mini_id}.py
Finalize Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
Finalize 機能を提供します。
"""
import sys
import os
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
    """Finalize リクエストモデル"""
    raw_result: Optional[str] = None
    meta: Optional[Dict[str, Any]] = {{}}
    operation: Optional[str] = "summarize"
    candidates: Optional[List[Dict[str, Any]]] = None
    context: Optional[Dict[str, Any]] = None


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_URL", "http://127.0.0.1:8100")
MINI_ID = os.getenv("MINI_ID", "{mini_id}")
MINI_PORT = int(os.getenv("MINI_PORT", "{port}"))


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
    import re
    
    final_text = raw_result.strip()
    final_text = re.sub(r'\\n{{3,}}', '\\n\\n', final_text)
    
    quality = 0.95
    notes = []
    
    if len(final_text) < 50:
        notes.append("結果が短い可能性があります")
    
    return {{
        "final": final_text,
        "quality": quality,
        "notes": notes
    }}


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
    return {{
        "status": "ok",
        "service": "{mini_id}",
        "version": "1.0.0"
    }}


@app.post("/finalize")
async def finalize(request: FinalizeRequest) -> Dict[str, Any]:
    """
    Finalize エンドポイント
    
    Parameters
    ----------
    request : FinalizeRequest
        Finalize リクエスト
    
    Returns
    -------
    Dict[str, Any]
        Finalize 結果
    """
    try:
        if request.candidates and len(request.candidates) > 1:
            operation = request.context.get("operation", "summarize") if request.context else (request.operation or "summarize")
            candidate_results = []
            for candidate in request.candidates:
                raw_result = candidate.get("raw_result", "")
                if raw_result:
                    candidate_results.append(raw_result)
            
            if candidate_results:
                base_result = candidate_results[0]
                result = finalize_text(base_result, operation)
                result["notes"].append(f"候補{{len(candidate_results)}}件から統合")
                return {{"status": "ok", **result}}
            else:
                raise ValueError("No valid candidates provided")
        elif request.raw_result:
            result = finalize_text(request.raw_result, request.operation or "summarize")
            return {{"status": "ok", **result}}
        else:
            raise ValueError("Either raw_result or candidates must be provided")
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Finalize処理中にエラーが発生しました: {{str(e)}}"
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
    return {{
        "service": "Finalize Mini Service",
        "version": "1.0.0",
        "mini_id": MINI_ID,
        "endpoints": {{
            "health": "/health",
            "finalize": "/finalize (POST)"
        }}
    }}


# ====== 起動時ハンドシェイク ======
@app.on_event("startup")
async def startup_handshake():
    """
    Mini 起動時に NoStall に対してハンドシェイクを送信
    """
    mini_base_url = f"http://127.0.0.1:{{MINI_PORT}}"
    
    payload = {{
        "mini_id": MINI_ID,
        "model": "{model}",
        "abilities": ["finalize"],
        "version": "1.0.0",
        "heartbeat": 10,
        "endpoints": {{
            "finalize": f"{{mini_base_url}}/finalize",
            "health": f"{{mini_base_url}}/health"
        }}
    }}
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{{NO_STALL_BASE_URL}}/api/minis/handshake",
                json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            print(f"[Mini Handshake] registered: mini_id={{MINI_ID}}, role={{data.get('assigned_role')}}, heartbeat_interval={{data.get('heartbeat_interval')}}")
    except Exception as e:
        print(f"[Mini Handshake] failed: {{e}}")


if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Finalize Mini Service を起動します...")
    print(f"Mini ID: {{MINI_ID}}")
    print(f"NoStall URL: {{NO_STALL_BASE_URL}}")
    print(f"Port: {{MINI_PORT}}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )
'''
    
    else:
        raise ValueError(f"Unknown role: {role}")
    
    return template


def generate_launch_script_ps1(mini_id: str, port: int) -> str:
    """
    PowerShell起動スクリプトを生成
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    port : int
        ポート番号
    
    Returns
    -------
    str
        PowerShellスクリプトの内容
    """
    # ファイル名からモジュールパスを生成（mini_commit_001.py -> mini_commit_001）
    module_name = mini_id
    
    script = f'''# PowerShell起動スクリプト: {mini_id}
# 自動生成されたスクリプト - 手動編集可能

$env:MINI_ID = "{mini_id}"
$env:MINI_PORT = "{port}"
$env:NOSTALL_URL = "http://127.0.0.1:8100"

Write-Host "============================================================"
Write-Host "Starting {mini_id} on port {port}"
Write-Host "============================================================"

uvicorn no_stall_ai.no_stall.mini_services.{module_name}:app `
    --host 127.0.0.1 `
    --port {port} `
    --reload
'''
    return script


def generate_launch_script_bat(mini_id: str, port: int) -> str:
    """
    BAT起動スクリプトを生成
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    port : int
        ポート番号
    
    Returns
    -------
    str
        BATスクリプトの内容
    """
    module_name = mini_id
    
    script = f'''@echo off
REM BAT起動スクリプト: {mini_id}
REM 自動生成されたスクリプト - 手動編集可能

set MINI_ID={mini_id}
set MINI_PORT={port}
set NOSTALL_URL=http://127.0.0.1:8100

echo ============================================================
echo Starting {mini_id} on port {port}
echo ============================================================

python -m uvicorn no_stall_ai.no_stall.mini_services.{module_name}:app --host 127.0.0.1 --port {port}
'''
    return script


def send_handshake(mini_id: str, role: str, port: int, model: str) -> bool:
    """
    ハンドシェイクを送信
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    role : str
        ロール
    port : int
        ポート番号
    model : str
        モデル名
    
    Returns
    -------
    bool
        成功した場合True
    """
    mini_base_url = f"http://127.0.0.1:{port}"
    
    payload = {
        "mini_id": mini_id,
        "model": model,
        "abilities": [role],
        "version": "1.0.0",
        "heartbeat": 10,
        "endpoints": {
            role: f"{mini_base_url}/{role}",
            "health": f"{mini_base_url}/health"
        }
    }
    
    try:
        resp = requests.post(
            f"{HUB_URL}/api/minis/handshake",
            json=payload,
            timeout=5
        )
        resp.raise_for_status()
        data = resp.json()
        print(f"  ✅ Handshake成功: {mini_id} -> role={data.get('assigned_role')}")
        return True
    except Exception as e:
        print(f"  ⚠️  Handshake失敗: {mini_id} -> {e}")
        return False


def launch_mini(mini_id: str, port: int, use_ps1: bool = True) -> Optional[subprocess.Popen]:
    """
    Miniを起動
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    port : int
        ポート番号
    use_ps1 : bool
        PowerShellを使用する場合True
    
    Returns
    -------
    Optional[subprocess.Popen]
        プロセスオブジェクト（失敗時はNone）
    """
    module_name = mini_id
    
    try:
        if use_ps1 and sys.platform == "win32":
            # PowerShellを使用
            script_path = SCRIPTS_DIR / f"run_{mini_id}.ps1"
            cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script_path)]
        else:
            # Python直接実行
            cmd = [
                sys.executable,
                "-m", "uvicorn",
                f"no_stall_ai.no_stall.mini_services.{module_name}:app",
                "--host", "127.0.0.1",
                "--port", str(port)
            ]
        
        # 環境変数を設定
        env = os.environ.copy()
        env["MINI_ID"] = mini_id
        env["MINI_PORT"] = str(port)
        env["NOSTALL_URL"] = HUB_URL
        
        # ログファイルパス
        log_file = LOGS_DIR / f"{mini_id}.log"
        
        # バックグラウンドで起動
        with open(log_file, "w", encoding="utf-8") as log:
            process = subprocess.Popen(
                cmd,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
            )
        
        print(f"  🚀 起動中: {mini_id} (PID: {process.pid})")
        return process
    
    except Exception as e:
        print(f"  ❌ 起動失敗: {mini_id} -> {e}")
        return None


def main():
    """メイン処理"""
    parser = argparse.ArgumentParser(
        description="NoStall Mini Auto-Generator - 複数のMiniノードを自動生成・起動"
    )
    parser.add_argument(
        "--count",
        type=int,
        required=True,
        help="生成するMiniの数"
    )
    parser.add_argument(
        "--role",
        type=str,
        default=DEFAULT_ROLE,
        choices=["commit", "clarify", "finalize"],
        help=f"Miniのロール（デフォルト: {DEFAULT_ROLE}）"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        help=f"モデル名（デフォルト: {DEFAULT_MODEL}）"
    )
    parser.add_argument(
        "--start-port",
        type=int,
        default=DEFAULT_START_PORT,
        help=f"開始ポート番号（デフォルト: {DEFAULT_START_PORT}）"
    )
    parser.add_argument(
        "--launch",
        action="store_true",
        help="生成後に自動起動する"
    )
    
    args = parser.parse_args()
    
    # ディレクトリ作成
    ensure_directories()
    
    print("=" * 60)
    print("NoStall Mini Auto-Generator")
    print("=" * 60)
    print(f"Role: {args.role}")
    print(f"Count: {args.count}")
    print(f"Model: {args.model}")
    print(f"Start Port: {args.start_port}")
    print(f"Auto Launch: {args.launch}")
    print("=" * 60)
    print()
    
    generated_minis = []
    processes = []
    
    # 各Miniを生成
    for i in range(1, args.count + 1):
        mini_id = generate_mini_id(args.role, i)
        port = args.start_port + i - 1
        
        print(f"[{i}/{args.count}] Generating {mini_id} (port: {port})...")
        
        # Pythonファイル生成
        mini_file_path = MINI_SERVICES_DIR / f"{mini_id}.py"
        mini_code = generate_mini_file(mini_id, args.role, port, args.model)
        
        with open(mini_file_path, "w", encoding="utf-8") as f:
            f.write(mini_code)
        print(f"  ✅ Pythonファイル生成: {mini_file_path}")
        
        # PowerShellスクリプト生成
        ps1_path = SCRIPTS_DIR / f"run_{mini_id}.ps1"
        ps1_code = generate_launch_script_ps1(mini_id, port)
        with open(ps1_path, "w", encoding="utf-8") as f:
            f.write(ps1_code)
        print(f"  ✅ PowerShellスクリプト生成: {ps1_path}")
        
        # BATスクリプト生成
        bat_path = SCRIPTS_DIR / f"run_{mini_id}.bat"
        bat_code = generate_launch_script_bat(mini_id, port)
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(bat_code)
        print(f"  ✅ BATスクリプト生成: {bat_path}")
        
        # ログディレクトリ確認（既に作成済み）
        print(f"  ✅ ログディレクトリ確認: {LOGS_DIR}")
        
        generated_minis.append({
            "mini_id": mini_id,
            "port": port,
            "python_file": mini_file_path,
            "ps1_script": ps1_path,
            "bat_script": bat_path
        })
        
        print()
    
    # 自動起動が指定されている場合
    if args.launch:
        print("=" * 60)
        print("🚀 Auto-Launching Minis...")
        print("=" * 60)
        print()
        
        for mini_info in generated_minis:
            mini_id = mini_info["mini_id"]
            port = mini_info["port"]
            
            print(f"Launching {mini_id}...")
            
            # Miniを起動
            process = launch_mini(mini_id, port)
            if process:
                processes.append((mini_id, process))
            
            # 少し待機してから次のMiniを起動
            time.sleep(2)
        
        print()
        print("=" * 60)
        print("⏳ Waiting for Minis to start...")
        print("=" * 60)
        
        # Miniが起動するまで待機
        time.sleep(5)
        
        # ハンドシェイクを送信
        print()
        print("=" * 60)
        print("🤝 Sending Handshakes...")
        print("=" * 60)
        print()
        
        for mini_info in generated_minis:
            mini_id = mini_info["mini_id"]
            port = mini_info["port"]
            
            send_handshake(mini_id, args.role, port, args.model)
            time.sleep(0.5)  # ハンドシェイク間隔
    
    # 完了メッセージ
    print()
    print("=" * 60)
    print("✅ Generation Complete!")
    print("=" * 60)
    print()
    print(f"Generated {len(generated_minis)} Mini(s):")
    for mini_info in generated_minis:
        print(f"  - {mini_info['mini_id']} (port: {mini_info['port']})")
    print()
    
    if args.launch:
        print(f"Launched {len(processes)} Mini(s) in background")
        print()
        print("To stop Minis, close the console windows or use:")
        print("  taskkill /F /FI \"WINDOWTITLE eq *uvicorn*\"")
        print()
    else:
        print("To launch Minis manually:")
        print(f"  cd {SCRIPTS_DIR}")
        print(f"  .\\run_{generated_minis[0]['mini_id']}.ps1")
        print()


if __name__ == "__main__":
    main()

