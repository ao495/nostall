"""
clarify_mini.py
Clarify Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
既存の ClarifyMini クラスを利用して Clarify 機能を提供します。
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
import sys
from pathlib import Path

# Zero-Token Protocol のインポート
try:
    from no_stall_ai.no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse
    ZERO_TOKEN_TYPES_AVAILABLE = True
except ImportError:
    try:
        # 相対インポートを試す
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        from no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse
        ZERO_TOKEN_TYPES_AVAILABLE = True
    except ImportError:
        ZERO_TOKEN_TYPES_AVAILABLE = False
        # フォールバック: 簡易型定義
        class ZeroTokenRequest(BaseModel):
            op: str
            intent: str
            args: Dict[str, Any]
            mode: str = "zero_token"
        
        class ZeroTokenResponse(BaseModel):
            result: str
            next: Optional[str] = None
            confidence: float = 1.0
            data: Optional[Dict[str, Any]] = None
            error: Optional[Dict[str, Any]] = None

# Auto Depth Loop: 共通ユーティリティ
try:
    from no_stall_ai.no_stall.mini_services.utils import is_stable_answers
except ImportError:
    # フォールバック: 直接定義
    def is_stable_answers(history: List[str]) -> bool:
        """直近2つの回答が「ほぼ同じ」なら安定とみなす"""
        if len(history) < 2:
            return False
        a = history[-1].strip()
        b = history[-2].strip()
        if not a or not b:
            return False
        if a == b:
            return True
        la, lb = len(a), len(b)
        if la == 0 or lb == 0:
            return False
        diff = abs(la - lb) / max(la, lb)
        return diff < 0.05  # 5%未満

# ClarifyMini のインポート（遅延インポート対応）
# 注意: モジュールレベルで ClarifyMini を直接インポートしない
# get_clarify_mini() 内で遅延インポートする
_CLARIFY_MINI_CLASS = None
CLARIFY_MINI_AVAILABLE = False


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
    mode: Optional[str] = None  # "clarify", "projection" など
    context: Optional[Dict[str, Any]] = None
    options: Optional[Dict[str, Any]] = None  # Auto Depth Loop: depthを含む


class HealthResponse(BaseModel):
    """Health レスポンスモデル"""
    status: str
    service: str
    version: str


# ClarifyMini インスタンス（シングルトン）
_clarify_mini_instance = None


def get_clarify_mini():
    """
    ClarifyMini インスタンスを取得（シングルトン・遅延初期化）
    
    Returns
    -------
    ClarifyMini インスタンス
    """
    global _clarify_mini_instance, _CLARIFY_MINI_CLASS, CLARIFY_MINI_AVAILABLE
    
    if _clarify_mini_instance is None:
        # ClarifyMini クラスが利用可能か確認
        clarify_class = _CLARIFY_MINI_CLASS
        
        if clarify_class is None:
            # 遅延インポートを再試行
            try:
                from no_stall.minis.clarify_mini.clarify_core import ClarifyMini as _ClarifyMiniClass
                clarify_class = _ClarifyMiniClass
                _CLARIFY_MINI_CLASS = _ClarifyMiniClass
                CLARIFY_MINI_AVAILABLE = True
            except ImportError as e1:
                try:
                    from .clarify_core import ClarifyMini as _ClarifyMiniClass
                    clarify_class = _ClarifyMiniClass
                    _CLARIFY_MINI_CLASS = _ClarifyMiniClass
                    CLARIFY_MINI_AVAILABLE = True
                except ImportError as e2:
                    import logging
                    logger = logging.getLogger("clarify_mini")
                    logger.error(f"[ClarifyMini] Import failed: {e1}, {e2}")
                    raise ImportError(
                        f"ClarifyMini could not be imported. "
                        f"First attempt: {e1}, Second attempt: {e2}"
                    ) from e2
        
        if clarify_class is None:
            raise RuntimeError("ClarifyMini class is not available after import attempts")
        
        try:
            _clarify_mini_instance = clarify_class(
                mini_id="clarify_mini_service",
                heartbeat_interval=5,
                hub_api_url="http://127.0.0.1:8100",
                skill="clarify"
            )
        except Exception as e:
            import logging
            logger = logging.getLogger("clarify_mini")
            logger.error(f"[ClarifyMini] Instance creation failed: {e}")
            raise RuntimeError(f"Failed to create ClarifyMini instance: {e}") from e
    
    return _clarify_mini_instance


# ====== 環境変数 ======
NO_STALL_BASE_URL = os.getenv("NOSTALL_HUB_URL", os.getenv("NOSTALL_URL", "http://127.0.0.1:8100"))
MINI_ID = os.getenv("MINI_ID", "mini_clarify_default")
MINI_PORT = int(os.getenv("MINI_PORT", "8301"))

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
    Clarify エンドポイント（Auto Depth Loop対応）
    
    テキストを受け取り、明確化が必要かどうかを判定し、
    必要に応じて質問リストを返します。
    深度ループで多段思考を実行します。
    
    Parameters
    ----------
    request : ClarifyRequest
        Clarify リクエスト（text, operation, options）
    
    Returns
    -------
    Dict[str, Any]
        Clarify 結果
        - status: "ok" | "error"
        - clarify_needed: bool
        - clarified_text: str
        - questions: List[str] (clarify_needed=True の場合)
        - used_depth: int (実際に使用した深度)
        - max_depth: int (最大深度)
        - history: List[str] (深度ループの履歴)
    """
    try:
        # Auto Depth Loop: depthをoptionsから読み取る
        options = request.options or {}
        depth = options.get("depth") or 2
        try:
            depth = int(depth)
        except Exception:
            depth = 2
        depth = max(1, min(16, depth))
        
        clarify_mini = get_clarify_mini()
        
        # 深度ループ: 多段思考
        answers: List[str] = []
        last_reasoning: Optional[str] = None
        
        # ログ出力用（簡易版）
        import logging
        logger = logging.getLogger("clarify_mini")
        
        logger.info(f"[ClarifyMini] Starting depth loop: max_depth={depth}, text_len={len(request.text)}")
        
        for i in range(depth):
            logger.info(f"[ClarifyMini] step={i + 1}/{depth}")
            # 既存のClarify処理を実行
            result = clarify_mini.execute_task(
                task="clarify",
                params={
                    "text": request.text,
                    "operation": request.operation,
                    "step": i,
                    "history": answers,
                    "context": request.context
                }
            )
            
            # 結果を取得
            clarified_text = result.get("clarified_text") or result.get("original_text") or request.text
            reasoning = result.get("reasoning")
            
            answers.append(clarified_text)
            last_reasoning = reasoning
            
            # 安定してきたら早期打ち切り
            if is_stable_answers(answers):
                logger.info(f"[ClarifyMini] Early stop at step {i + 1} (stable answers)")
                break
        
        final_answer = answers[-1] if answers else request.text
        used_depth = len(answers)
        logger.info(f"[ClarifyMini] Completed: used_depth={used_depth}/{depth}")
        
        # 既存の形式との互換性を保つ
        base_result = clarify_mini.execute_task(
            task="clarify",
            params={
                "text": request.text,
                "operation": request.operation
            }
        )
        
        return {
            "status": "ok",
            "used_depth": used_depth,
            "max_depth": depth,
            "clarified_text": final_answer,
            "history": answers,
            "reasoning": last_reasoning,
            # 既存形式との互換性
            "clarify_needed": base_result.get("clarify_needed", False),
            "questions": base_result.get("questions", []),
            "original_text": request.text
        }
    
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Clarify処理中にエラーが発生しました: {str(e)}"
        )


def _handle_github_optimize_repo_structure(args: Dict[str, Any]) -> Dict[str, Any]:
    """
    GitHubリポ最適化（簡易版）のハンドラ
    """
    import requests  # GitHub API呼び出し用
    
    repo = args.get("repo_full") or args.get("repo")
    if not repo:
        return {
            "result": "error",
            "next": "abort",
            "confidence": 0.0,
            "error": {
                "code": "MISSING_REPO",
                "message": "repo_full is required",
                "suggestion": "abort",
            },
        }

    # README取得（mainブランチを想定）
    readme_text = ""
    try:
        url = f"https://raw.githubusercontent.com/{repo}/main/README.md"
        r = requests.get(url, timeout=5)
        if r.status_code == 200:
            readme_text = r.text
    except Exception:
        readme_text = ""

    # READMEの簡易診断
    missing_sections = []
    required_sections = {
        "Installation": ["install", "setup"],
        "Usage": ["usage", "how to use"],
        "Examples": ["example", "sample"],
        "Contributing": ["contributing"],
        "License": ["license"],
    }
    readme_lower = readme_text.lower() if readme_text else ""
    for sec_name, keywords in required_sections.items():
        if not any(k in readme_lower for k in keywords):
            missing_sections.append(sec_name)

    # 推奨ファイル
    recommended_files = [
        ("LICENSE", "Project license"),
        (".github/ISSUE_TEMPLATE/bug_report.md", "Bug report template"),
        (".github/PULL_REQUEST_TEMPLATE.md", "Pull Request template"),
    ]
    missing_files = [
        {"path": path, "description": desc} for path, desc in recommended_files
    ]

    # 簡易README案
    improved_readme = "# Project Improvement Draft\n\n"
    for sec in missing_sections:
        improved_readme += f"## {sec}\n(Write details here)\n\n"

    return {
        "result": "ok",
        "next": "done",
        "confidence": 0.85,
        "data": {
            "repo": repo,
            "readme_improvement": {
                "missing_sections": missing_sections,
                "suggestions": [f"Add '{s}' section" for s in missing_sections],
                "improved_readme": improved_readme,
            },
            "structure_diagnosis": {
                "issues": [],
                "suggestions": [i["description"] for i in missing_files],
            },
            "missing_files": missing_files,
        },
    }


@app.post("/zero_token/execute")
async def zero_token_execute(request: ZeroTokenRequest) -> Dict[str, Any]:
    """
    ゼロトークン通信実行エンドポイント
    
    記号ベースで Clarify 処理を実行し、記号ベースで結果を返す
    
    Parameters
    ----------
    request : ZeroTokenRequest
        ゼロトークンリクエスト
    
    Returns
    -------
    Dict[str, Any]
        ゼロトークンレスポンス
    """
    # clarify または analyze を受け付ける
    if request.op not in ("clarify", "analyze"):
        response = ZeroTokenResponse(
            result="error",
            next="abort",
            confidence=0.0,
            error={
                "code": "INVALID_OP",
                "message": f"ClarifyMini supports 'clarify'/'analyze', got '{request.op}'",
                "suggestion": "abort"
            }
        )
        return response.model_dump() if hasattr(response, 'model_dump') else response.dict()
    
    try:
        clarify_mini = get_clarify_mini()
        
        # 意図からテキストを抽出（args から取得）
        text = request.args.get("text", "")
        if not text:
            # intent から推測
            text = request.intent
        
        # GitHub最適化 intent の場合は専用ハンドラ
        if request.intent == "github_optimize_repo_structure":
            result = _handle_github_optimize_repo_structure(request.args or {})
            return result

        # Clarify 処理を実行（通常パス）
        result = clarify_mini.execute_task(
            task="clarify",
            params={
                "text": text,
                "operation": request.args.get("operation", "clarify"),
                "context": request.args.get("context")
            }
        )
        
        # 記号化: 自然言語結果を記号に変換
        clarify_needed = result.get("clarify_needed", False)
        clarified_text = result.get("clarified_text") or result.get("original_text", text)
        
        # 意図を抽出（簡易版: intent から推測）
        intent_map = {
            "create_mini": "create_mini",
            "fix_error": "fix_error",
            "check_code": "check_code",
            "generate_code": "generate_code",
        }
        
        detected_intent = request.intent
        for key, value in intent_map.items():
            if key in text.lower() or key in request.intent.lower():
                detected_intent = value
                break
        
        # 引数を抽出
        extracted_args = {}
        if "mini" in text.lower() or "create_mini" in detected_intent.lower():
            # Mini 名を抽出
            import re
            mini_match = re.search(r'(\w+)[Mm]ini', text)
            if mini_match:
                extracted_args["name"] = mini_match.group(1).lower() + "_mini"
            
            # ポート番号を抽出
            port_match = re.search(r'port[:\s]*(\d+)', text, re.IGNORECASE)
            if port_match:
                extracted_args["port"] = int(port_match.group(1))
        
        # 信頼度を計算
        confidence = 0.9 if not clarify_needed else 0.7
        
        # 次の操作を決定
        if clarify_needed:
            next_op = "check"  # 明確化が必要な場合はチェック
        else:
            next_op = "check"  # 明確化済みの場合はチェック
        
        response = ZeroTokenResponse(
            result="ok",
            next=next_op,
            confidence=confidence,
            data={
                "clarified": {
                    "task": detected_intent,
                    "target": extracted_args.get("name", ""),
                    "steps": ["clarify", "check", "generate"] if detected_intent == "create_mini" else ["clarify", "check"],
                    "args": extracted_args
                },
                "clarify_needed": clarify_needed,
                "clarified_text": clarified_text[:200] if len(clarified_text) > 200 else clarified_text  # 長すぎる場合は省略
            }
        )
        # Pydantic v2 互換性: model_dump() を優先、なければ dict()
        return response.model_dump() if hasattr(response, 'model_dump') else response.dict()
    
    except Exception as e:
        import logging
        import traceback
        logger = logging.getLogger("clarify_mini")
        error_trace = traceback.format_exc()
        logger.error(f"[ClarifyMini] Zero-Token execute failed: {e}\n{error_trace}")
        
        response = ZeroTokenResponse(
            result="error",
            next="abort",
            confidence=0.0,
            error={
                "code": "EXECUTION_ERROR",
                "message": f"{type(e).__name__}: {str(e)}",
                "traceback": error_trace.split('\n')[-5:],  # 最後の5行
                "suggestion": "fallback_natural"
            }
        )
        # Pydantic v2 互換性: model_dump() を優先、なければ dict()
        return response.model_dump() if hasattr(response, 'model_dump') else response.dict()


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
        "endpoints": {
            "health": "/health",
            "clarify": "/clarify (POST)",
            "zero_token": "/zero_token/execute (POST)"
        }
    }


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
    # hub_app.py のエンドポイントをチェック
    health_endpoints = [
        f"{hub_url}/hub/minis/list",
        f"{hub_url}/hub/minis/status"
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
            "no_stall_ai.no_stall.hub_app:app",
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
            
            # ヘルスチェック（hub_app.py のエンドポイントをチェック）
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
    
    # hub_app.py の HandshakeRequest 形式に合わせる
    payload = {
        "mini_id": MINI_ID,
        "role": "clarification_specialist",
        "depth": None,  # Optional
        "module": "clarify_mini",
        "host": "127.0.0.1",
        "port": MINI_PORT,
        "metadata": {
            "version": "1.0.0",
            "abilities": ["clarify"],
            "endpoints": {
                "clarify": f"{mini_base_url}/clarify",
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
            print(f"[Mini Handshake] registered: mini_id={MINI_ID}, status={data.get('status')}")
    
    except Exception as e:
        print(f"[Mini Handshake] failed: {e}")
        # ハンドシェイク失敗は警告のみ（Mini は起動を続行）


# ====== 起動テスト用 ======
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Clarify Mini Service を起動します...")
    print(f"Mini ID: {MINI_ID}")
    print(f"NoStall URL: {NO_STALL_BASE_URL}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=MINI_PORT,
        log_level="info"
    )

