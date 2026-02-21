"""
NoStall API Server

FastAPIベースの NoStall API Server
Daemon・Mini・Backup・Config・Log情報を取得できるAPIサーバー
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from pathlib import Path
import json
import os
import sys
import requests
from datetime import datetime
from typing import Dict, List, Optional, Any

# Windows cp932 端末でも絵文字ログで落ちないように UTF-8 に固定
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# ============================================================================
# パス設定（__file__ を基準に resolve() を使用）
# ============================================================================
script_dir = Path(__file__).resolve().parent
project_root = script_dir  # project root is the same folder as api_server.py

# プロジェクトルートをパスに追加
sys.path.insert(0, str(project_root))

# ============================================================================
# 動的インポート: nostall_daemon.py
# ============================================================================
try:
    daemon_path = script_dir / "nostall_daemon.py"
    if daemon_path.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("nostall_daemon", daemon_path)
        nostall_daemon = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(script_dir))
        spec.loader.exec_module(nostall_daemon)
        
        send_daily_summary_to_slack = nostall_daemon.send_daily_summary_to_slack
        backup_metrics = nostall_daemon.backup_metrics
        load_metrics = nostall_daemon.load_metrics
        cleanup_old_backups = nostall_daemon.cleanup_old_backups
        print("[API Server] ✅ nostall_daemon モジュールを読み込みました")
    else:
        raise ImportError(f"nostall_daemon.py not found: {daemon_path}")
except Exception as e:
    print(f"[API Server] ⚠️ インポートエラー: {e}")
    print("[API Server] ⚠️ nostall_daemon モジュールが見つかりません。フォールバック関数を使用します。")
    
    # フォールバック関数を定義
    def send_daily_summary_to_slack(metrics: Dict, cleanup_info: tuple) -> None:
        print("[API Server] ⚠️ send_daily_summary_to_slack が利用できません。")
    
    def backup_metrics() -> None:
        print("[API Server] ⚠️ backup_metrics が利用できません。")
    
    def load_metrics() -> Dict:
        return {}
    
    def cleanup_old_backups(days: int = 30) -> tuple:
        return (0, 0.0)

# ============================================================================
# 動的インポート: mini_monitor.py
# ============================================================================
try:
    mini_monitor_path = script_dir / "mini_monitor.py"
    if mini_monitor_path.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("mini_monitor", mini_monitor_path)
        mini_monitor = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(script_dir))
        spec.loader.exec_module(mini_monitor)
        
        collect_mini_status = mini_monitor.collect_mini_status
        notify_mini_anomalies = mini_monitor.notify_mini_anomalies
        print("[API Server] ✅ mini_monitor モジュールを読み込みました")
    else:
        raise ImportError(f"mini_monitor.py not found: {mini_monitor_path}")
except Exception as e:
    print(f"[API Server] ⚠️ インポートエラー: {e}")
    print("[API Server] ⚠️ mini_monitor モジュールが見つかりません。フォールバック関数を使用します。")
    
    # フォールバック関数を定義
    def collect_mini_status() -> Dict[str, Any]:
        print("[API Server] ⚠️ collect_mini_status が利用できません。")
        return {}
    
    def notify_mini_anomalies(status_data: Dict[str, Any]) -> None:
        print("[API Server] ⚠️ notify_mini_anomalies が利用できません。")

# ============================================================================
# 動的インポート: dashboard_cli_free.py (flux_free/)
# ============================================================================
# --- ADD THIS ---
import sys
sys.path.insert(0, str(script_dir.parent / "flux_free"))
# --- END ---

try:
    # flux_free は project_root の親ディレクトリにある
    dashboard_module_path = script_dir.parent / "flux_free" / "dashboard_cli_free.py"
    if dashboard_module_path.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("dashboard_cli_free", dashboard_module_path)
        dashboard_cli_free = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(dashboard_module_path.parent))
        spec.loader.exec_module(dashboard_cli_free)
        
        generate_dashboard = dashboard_cli_free.generate_dashboard
        print("[API Server] ✅ dashboard_cli_free モジュールを読み込みました")
    else:
        raise ImportError(f"dashboard_cli_free.py not found: {dashboard_module_path}")
except Exception as e:
    print(f"[API Server] ⚠️ インポートエラー: {e}")
    print("[API Server] ⚠️ dashboard_cli_free モジュールが見つかりません。フォールバック関数を使用します。")
    
    # フォールバック関数を定義
    def generate_dashboard(**kwargs) -> bool:
        print("[API Server] ⚠️ generate_dashboard が利用できません。")
        return False

# ============================================================================
# FastAPI アプリケーション作成
# ============================================================================
app = FastAPI(
    title="NoStall API",
    description="NoStall Daemon API Server",
    version="1.0.0"
)

# CORS ミドルウェア設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 本番環境では適切なオリジンを設定
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# MiniAdapters のインポート
# ============================================================================
try:
    from mini_adapters import get_adapter, get_adapter_from_profile
    print("[API Server] ✅ MiniAdapters モジュールを読み込みました")
except Exception as e:
    print(f"[API Server] ⚠️ MiniAdapters インポートエラー: {e}")
    get_adapter = None
    get_adapter_from_profile = None

# ============================================================================
# NoStall ローカルエンジンのインポート
# ============================================================================
try:
    from nostall_local_engine import append_engine_log, ensure_environment
    ensure_environment()
    print("[API Server] ✅ nostall_local_engine モジュールを読み込みました")
except Exception as e:
    print(f"[API Server] ⚠️ nostall_local_engine インポートエラー: {e}")
    # フォールバック関数
    def append_engine_log(message: str) -> None:
        pass

# ============================================================================
# ファイルパス設定
# ============================================================================
CONFIG_PATH = script_dir / "daemon_config.json"
LOG_DIR = script_dir / "daemon_logs"
STATUS_PATH = LOG_DIR / "daemon_metrics.json"
SCHEDULER_LOG_PATH = LOG_DIR / "scheduler.log"
ERROR_LOG_PATH = LOG_DIR / "errors.log"
DASHBOARD_OUTPUT_PATH = script_dir.parent / "flux_free" / "dashboard.png"

# ローカル推論安定化のための既定値
DEFAULT_CHAT_TIMEOUT_SEC = int(os.getenv("NOSTALL_CHAT_TIMEOUT_SEC", "90"))
MIN_CHAT_TIMEOUT_SEC = int(os.getenv("NOSTALL_MIN_CHAT_TIMEOUT_SEC", "45"))
DEFAULT_FALLBACK_MODELS = os.getenv(
    "NOSTALL_FALLBACK_MODELS",
    "phi3:latest,llama3.2:latest,deepseek-coder:1.3b",
)
GEMINI_BASE_URL = os.getenv(
    "NOSTALL_GEMINI_BASE_URL",
    os.getenv("GEMINI_OPENAI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai"),
).rstrip("/")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_DEFAULT_MODEL = os.getenv("NOSTALL_GEMINI_MODEL", "gemini-2.0-flash")

# ============================================================================
# Pydantic モデル定義
# ============================================================================
class NoStallQuery(BaseModel):
    """NoStall API クエリスキーマ"""
    input: str
    model: Optional[str] = "qwen2.5-coder:1.5b-instruct"
    mode: Optional[str] = "auto"
    timeout_seconds: Optional[int] = 60

class NoStallResponse(BaseModel):
    """NoStall API レスポンススキーマ"""
    output: str
    status: str
    model: str
    error: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None

class ChatMessage(BaseModel):
    """OpenAI 互換チャットメッセージスキーマ"""
    role: str
    content: str

class ChatRequest(BaseModel):
    """OpenAI 互換チャットリクエストスキーマ"""
    model: str
    messages: List[ChatMessage]
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None
    timeout_seconds: Optional[int] = 60
    stream: Optional[bool] = False

class ChatChoice(BaseModel):
    """OpenAI 互換チャイス"""
    index: int
    message: ChatMessage
    finish_reason: str

class ChatUsage(BaseModel):
    """OpenAI 互換使用統計"""
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int

class ChatResponse(BaseModel):
    """OpenAI 互換チャットレスポンススキーマ"""
    id: str
    object: str
    created: int
    model: str
    choices: List[ChatChoice]
    usage: ChatUsage


def _normalize_timeout_seconds(raw_timeout: Optional[int]) -> int:
    """Normalize timeout to avoid unstable short defaults from clients."""
    if isinstance(raw_timeout, int) and raw_timeout > 0:
        return max(raw_timeout, MIN_CHAT_TIMEOUT_SEC)
    return max(DEFAULT_CHAT_TIMEOUT_SEC, MIN_CHAT_TIMEOUT_SEC)


def _build_model_retry_order(primary_model: Optional[str]) -> List[str]:
    """Build retry order for local Ollama calls without duplicate model entries."""
    ordered: List[str] = []
    seen = set()

    if primary_model:
        normalized = primary_model.strip()
        if normalized:
            ordered.append(normalized)
            seen.add(normalized)

    for model in DEFAULT_FALLBACK_MODELS.split(","):
        normalized = model.strip()
        if normalized and normalized not in seen:
            ordered.append(normalized)
            seen.add(normalized)

    if not ordered:
        ordered.append("qwen2.5-coder:1.5b-instruct")
    return ordered


def _is_gemini_model(model_name: Optional[str]) -> bool:
    if not model_name:
        return False
    normalized = model_name.strip().lower()
    return normalized == "gemini-code" or normalized.startswith("gemini")


def _gemini_endpoint() -> str:
    if GEMINI_BASE_URL.endswith("/chat/completions"):
        return GEMINI_BASE_URL
    return f"{GEMINI_BASE_URL}/chat/completions"


def _call_gemini_compatible(
    messages: List[ChatMessage],
    model_name: str,
    timeout_sec: int,
    temperature: float,
    max_tokens: Optional[int],
) -> tuple[str, str, int]:
    """Call Gemini via OpenAI-compatible endpoint."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    resolved_model = GEMINI_DEFAULT_MODEL if model_name.strip().lower() == "gemini-code" else model_name
    payload: Dict[str, Any] = {
        "model": resolved_model,
        "messages": [{"role": m.role, "content": m.content} for m in messages],
        "temperature": temperature,
        "stream": False,
    }
    if isinstance(max_tokens, int) and max_tokens > 0:
        payload["max_tokens"] = max_tokens

    headers = {
        "Authorization": f"Bearer {GEMINI_API_KEY}",
        "Content-Type": "application/json",
    }

    started = datetime.now().timestamp()
    response = requests.post(
        _gemini_endpoint(),
        json=payload,
        headers=headers,
        timeout=timeout_sec,
    )
    response.raise_for_status()
    data = response.json()
    choices = data.get("choices", [])
    if not choices:
        raise ValueError("Gemini response has no choices")
    content = choices[0].get("message", {}).get("content")
    if not isinstance(content, str):
        raise ValueError("Gemini response content is missing")
    latency_ms = int((datetime.now().timestamp() - started) * 1000)
    return content, resolved_model, latency_ms

# Jinja2テンプレート設定
templates_dir = script_dir / "templates"
templates_dir.mkdir(exist_ok=True)
templates = Jinja2Templates(directory=str(templates_dir))

# ============================================================================
# エンドポイント定義
# ============================================================================

@app.get("/api/health")
def health_check() -> Dict[str, str]:
    """
    API稼働確認
    
    Returns:
        APIの状態とタイムスタンプ
    """
    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "message": "NoStall API is running"
    }


@app.get("/api/status")
def get_status() -> Dict[str, Any]:
    """
    Daemon／Mini／Backupの統合状態を取得
    
    Returns:
        Daemon/Mini/Backupの統合状態（None/undefined を許さない形式）
    
    Raises:
        HTTPException: メトリクスファイルが見つからない場合
    """
    try:
        if not STATUS_PATH.exists():
            # ファイルが存在しない場合は初期値を返す
            default_data = {
                "status": "ok",
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "uptime": 0
            }
            return {
                "status": "ok",
                "timestamp": datetime.now().isoformat(),
                "data": default_data
            }
        
        with open(STATUS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # None/undefined を許さない形式に正規化
        normalized_data = {
            "status": data.get("status", "ok"),
            "timestamp": data.get("timestamp") or datetime.now().isoformat(timespec="seconds"),
            "uptime": int(data.get("uptime", 0)) if data.get("uptime") is not None else 0,
            "total_checks": int(data.get("total_checks", 0)) if data.get("total_checks") is not None else 0,
            "anomalies_detected": int(data.get("anomalies_detected", 0)) if data.get("anomalies_detected") is not None else 0,
            "auto_restarts": int(data.get("auto_restarts", 0)) if data.get("auto_restarts") is not None else 0,
            "mini_status": data.get("mini_status", "unknown"),
            "mini_last_seen": data.get("mini_last_seen") if data.get("mini_last_seen") else "-",
            "mini_uptime": int(data.get("mini_uptime", 0)) if data.get("mini_uptime") is not None else 0,
        }
        
        return {
            "status": "ok",
            "timestamp": datetime.now().isoformat(),
            "data": normalized_data
        }
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to parse metrics file: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load status: {str(e)}"
        )


@app.get("/api/config")
def get_config() -> Dict[str, Any]:
    """
    設定の取得
    
    Returns:
        設定データ
    
    Raises:
        HTTPException: 設定ファイルが見つからない場合
    """
    try:
        if not CONFIG_PATH.exists():
            # 設定ファイルが存在しない場合はデフォルト設定を返す
            default_config = {
                "check_interval_sec": 10,
                "timeout_minutes": 5,
                "enable_slack": True,
                "enable_restart": True,
                "max_log_lines": 1000,
                "metrics_report_interval_minutes": 60,
                "daily_summary_time": "09:00"
            }
            return {
                "status": "ok",
                "timestamp": datetime.now().isoformat(),
                "data": default_config,
                "note": "Using default config (file not found)"
            }
        
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        
        return {
            "status": "ok",
            "timestamp": datetime.now().isoformat(),
            "data": cfg
        }
    except json.JSONDecodeError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to parse config file: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to load config: {str(e)}"
        )


@app.put("/api/config")
def update_config(cfg: Dict[str, Any]) -> Dict[str, str]:
    """
    設定の更新
    
    Args:
        cfg: 設定データ
    
    Returns:
        更新結果
    
    Raises:
        HTTPException: 設定の更新に失敗した場合
    """
    try:
        # 設定ファイルのディレクトリを作成
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        
        # 設定ファイルに書き込み
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        
        return {
            "result": "config_updated",
            "timestamp": datetime.now().isoformat(),
            "message": "Config file updated successfully"
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to update config: {str(e)}"
        )


@app.get("/api/minis/status")
def get_minis_status() -> Dict[str, Any]:
    """
    Mini群のステータスを取得
    
    Returns:
        Mini群のステータスデータ（None/undefined を許さない形式）
    
    Raises:
        HTTPException: ステータスの取得に失敗した場合
    """
    try:
        mini_status_raw = collect_mini_status()
        
        # None/undefined を許さない形式に変換
        minis_normalized: Dict[str, Dict[str, Any]] = {}
        for mini_id, info in mini_status_raw.items():
            minis_normalized[mini_id] = {
                "status": info.get("status", "unknown"),
                "last_heartbeat": info.get("last_heartbeat") if info.get("last_heartbeat") else None,
                "delay_sec": float(info.get("delay_sec", 0.0)) if info.get("delay_sec") is not None else 0.0,
                "uptime_hours": float(info.get("uptime_hours", 0.0)) if info.get("uptime_hours") is not None else 0.0,
            }
        
        return {
            "status": "ok",
            "timestamp": datetime.now().isoformat(),
            "mini_count": len(minis_normalized),
            "minis": minis_normalized
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get minis status: {str(e)}"
        )


@app.post("/api/minis/check-anomalies")
def check_minis_anomalies() -> Dict[str, Any]:
    """
    Mini群の異常をチェックし、検出した場合にSlack通知を送信
    
    Returns:
        チェック結果
    
    Raises:
        HTTPException: チェックに失敗した場合
    """
    try:
        mini_status = collect_mini_status()
        
        # 異常を検出
        stale_minis = [
            mini_id for mini_id, info in mini_status.items()
            if info.get("status") == "stale"
        ]
        error_minis = [
            mini_id for mini_id, info in mini_status.items()
            if info.get("status") == "error" or "error" in info
        ]
        
        # 通知を送信
        if stale_minis or error_minis:
            notify_mini_anomalies(mini_status)
        
        return {
            "status": "ok",
            "timestamp": datetime.now().isoformat(),
            "stale_count": len(stale_minis),
            "error_count": len(error_minis),
            "stale_minis": stale_minis,
            "error_minis": error_minis,
            "notification_sent": bool(stale_minis or error_minis)
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to check minis anomalies: {str(e)}"
        )


@app.post("/api/send-summary")
def trigger_summary() -> Dict[str, Any]:
    """
    Slack日次サマリー＋ダッシュボード生成を即時実行
    
    Returns:
        実行結果
    
    Raises:
        HTTPException: 実行に失敗した場合
    """
    try:
        # メトリクスを読み込み
        metrics = load_metrics()
        
        # バックアップを実行
        try:
            backup_metrics()
        except Exception as e:
            print(f"[API Server] ⚠️ バックアップエラー: {e}")
        
        # クリーンアップを実行
        try:
            cleanup_info = cleanup_old_backups(days=30)
        except Exception as e:
            print(f"[API Server] ⚠️ クリーンアップエラー: {e}")
            cleanup_info = (0, 0.0)
        
        # ダッシュボードを生成
        dashboard_success = False
        try:
            dashboard_success = generate_dashboard(
                metrics_path=STATUS_PATH,
                scheduler_log_path=SCHEDULER_LOG_PATH,
                errors_log_path=ERROR_LOG_PATH,
                output_path=DASHBOARD_OUTPUT_PATH,
                project_root=script_dir.parent / "flux_free"  # flux_free ディレクトリ
            )
        except Exception as e:
            print(f"[API Server] ⚠️ ダッシュボード生成エラー: {e}")
        
        # 日次サマリーを送信
        try:
            send_daily_summary_to_slack(metrics, cleanup_info)
        except Exception as e:
            print(f"[API Server] ⚠️ 日次サマリー送信エラー: {e}")
        
        return {
            "result": "summary_sent",
            "timestamp": datetime.now().isoformat(),
            "dashboard_generated": dashboard_success,
            "cleanup_info": {
                "deleted": cleanup_info[0],
                "freed_mb": cleanup_info[1]
            }
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send summary: {str(e)}"
        )


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    """
    ダッシュボードUIページ
    
    Returns:
        HTMLダッシュボードページ
    """
    try:
        return templates.TemplateResponse("dashboard.html", {"request": request})
    except Exception as e:
        # テンプレートが見つからない場合のフォールバック
        return HTMLResponse(
            content=f"""
            <html>
                <head><title>NoStall Dashboard</title></head>
                <body>
                    <h1>NoStall Dashboard</h1>
                    <p>⚠️ ダッシュボードテンプレートが見つかりません。</p>
                    <p>エラー: {str(e)}</p>
                    <p>テンプレートパス: {templates_dir / 'dashboard.html'}</p>
                </body>
            </html>
            """,
            status_code=404
        )


@app.get("/api/dashboard/image")
def get_dashboard_image() -> FileResponse:
    """
    ダッシュボード画像を取得
    
    Returns:
        ダッシュボード画像ファイル
    
    Raises:
        HTTPException: 画像ファイルが見つからない場合
    """
    if not DASHBOARD_OUTPUT_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="Dashboard image not found"
        )
    
    return FileResponse(
        path=str(DASHBOARD_OUTPUT_PATH),
        media_type="image/png",
        filename="dashboard.png"
    )


@app.post("/api/dashboard/generate")
def generate_dashboard_now() -> Dict[str, Any]:
    """
    ダッシュボードを即時生成
    
    Returns:
        生成結果
    
    Raises:
        HTTPException: ダッシュボード生成に失敗した場合
    """
    try:
        dashboard_success = generate_dashboard(
            metrics_path=STATUS_PATH,
            scheduler_log_path=SCHEDULER_LOG_PATH,
            errors_log_path=ERROR_LOG_PATH,
            output_path=DASHBOARD_OUTPUT_PATH,
            project_root=script_dir.parent / "flux_free"  # flux_free ディレクトリ
        )
        
        if dashboard_success:
            return {
                "result": "dashboard_generated",
                "timestamp": datetime.now().isoformat(),
                "dashboard_path": str(DASHBOARD_OUTPUT_PATH),
                "message": "Dashboard generated successfully"
            }
        else:
            raise HTTPException(
                status_code=500,
                detail="Failed to generate dashboard"
            )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate dashboard: {str(e)}"
        )


@app.post("/v1/nostall/query", response_model=NoStallResponse)
async def query_nostall(query: NoStallQuery) -> NoStallResponse:
    """
    NoStall × ローカル LLM クエリエンドポイント
    
    MiniAdapters を使用して複数モデルを統一管理。
    Continue や外部ツールから呼ぶ API。
    
    Args:
        query: NoStallQuery（input, model, mode, timeout_seconds）
    
    Returns:
        NoStallResponse（output, status, model, error, meta）
    """
    try:
        if not get_adapter:
            raise RuntimeError("MiniAdapters が利用できません")
        
        append_engine_log(
            f"[API] query_nostall called: input={query.input[:50] if query.input else ''}..., "
            f"model={query.model}, mode={query.mode}"
        )
        
        # アダプタを取得
        adapter = get_adapter(
            model=query.model,
            mode=query.mode,
            timeout=query.timeout_seconds or 30
        )
        
        # 推論実行
        result = adapter.generate(
            prompt=query.input,
            mode=query.mode
        )
        
        # ステータス判定
        status = "completed" if not result.get("error") else "error"
        
        append_engine_log(
            f"[API] query_nostall completed: status={status}, "
            f"model={result['model']}, latency={result['latency_ms']:.1f}ms, "
            f"drift={result.get('drift', 0.0):.2f}"
        )
        
        return NoStallResponse(
            output=result.get("text", ""),
            status=status,
            model=result.get("model", query.model),
            error=result.get("error"),
            meta={
                "mode": query.mode,
                "latency_ms": result.get("latency_ms"),
                "drift": result.get("drift"),
                "cached": result.get("cached", False),
                "attempt": result.get("attempt", 1),
                "timestamp": datetime.utcnow().isoformat(),
            }
        )
    
    except Exception as e:
        error_msg = f"NoStall query failed: {str(e)}"
        append_engine_log(f"[API] query_nostall error: {error_msg}")
        
        return NoStallResponse(
            output="",
            status="error",
            model=query.model or "unknown",
            error=error_msg,
            meta={
                "mode": query.mode,
                "timestamp": datetime.utcnow().isoformat(),
            }
        )


@app.get("/v1/models")
def list_models() -> Dict[str, Any]:
    """
    OpenAI 互換モデルリストエンドポイント
    
    Continue IDE などの OpenAI 互換クライアントが使用可能なモデルを列挙するために呼ぶ。
    
    Returns:
        OpenAI 互換形式でのモデルリスト
    """
    return {
        "object": "list",
        "data": [
            {
                "id": "nostall",
                "object": "model",
                "owned_by": "nostall",
                "permission": [],
                "created": 0,
                "root": "nostall",
                "parent": None
            },
            {
                "id": "qwen2.5-coder:1.5b-instruct",
                "object": "model",
                "owned_by": "nostall",
                "permission": [],
                "created": 0,
                "root": "qwen2.5-coder:1.5b-instruct",
                "parent": None
            },
            {
                "id": "gemini-code",
                "object": "model",
                "owned_by": "gemini",
                "permission": [],
                "created": 0,
                "root": GEMINI_DEFAULT_MODEL,
                "parent": None
            }
        ]
    }


@app.post("/v1/chat/completions")
def chat_completions(request: ChatRequest):
    """
    OpenAI 互換チャット完成エンドポイント
    
    Continue IDE などの OpenAI 互換クライアントから呼ぶ。
    """
    import uuid
    import time as time_module
    
    try:
        # メッセージを入力テキストに変換
        input_text = "\n".join(
            f"{msg.role}: {msg.content}" for msg in request.messages
        )
        
        append_engine_log(
            f"[API] chat_completions called: model={request.model}, "
            f"messages_count={len(request.messages)}"
        )
        if request.stream:
            append_engine_log("[API] stream=true requested. Returning SSE stream response.")
        
        # Ollama ローカルモデル経由で実行（必要に応じて Gemini へフォールバック）
        from nostall_local_engine import call_local_model
        
        model_name = request.model or "qwen2.5-coder:1.5b-instruct"
        timeout_sec = _normalize_timeout_seconds(request.timeout_seconds)
        retry_models = _build_model_retry_order(model_name)
        
        response_text = ""
        error_text = None
        served_model = model_name
        route_provider = "ollama"
        route_path = "local"
        route_latency_ms = 0
        retry_count = 0
        fallback_reason = ""
        
        try:
            if _is_gemini_model(model_name):
                # 明示的に Gemini を指定した場合は Gemini 優先ルートで実行
                response_text, served_model, route_latency_ms = _call_gemini_compatible(
                    messages=request.messages,
                    model_name=model_name,
                    timeout_sec=timeout_sec,
                    temperature=request.temperature or 0.7,
                    max_tokens=request.max_tokens,
                )
                route_provider = "gemini"
                route_path = "gemini_direct"
            else:
                # ローカルモデル呼び出し（タイムアウト時は別モデルへ自動フォールバック）
                last_error = None
                for idx, candidate_model in enumerate(retry_models, start=1):
                    retry_count = idx - 1
                    try:
                        started = datetime.now().timestamp()
                        append_engine_log(
                            f"[API] local_call attempt={idx}/{len(retry_models)} "
                            f"model={candidate_model} timeout={timeout_sec}s"
                        )
                        response_text = call_local_model(
                            model=candidate_model,
                            prompt=input_text,
                            timeout=timeout_sec
                        )
                        route_latency_ms = int((datetime.now().timestamp() - started) * 1000)
                        served_model = candidate_model
                        break
                    except Exception as candidate_error:
                        last_error = candidate_error
                        append_engine_log(
                            f"[API] local_call failed model={candidate_model} "
                            f"error={type(candidate_error).__name__}: {candidate_error}"
                        )
                        continue

                if not response_text and last_error is not None:
                    if GEMINI_API_KEY:
                        fallback_reason = f"local_failed:{type(last_error).__name__}"
                        append_engine_log(f"[API] fallback_to_gemini reason={fallback_reason}")
                        response_text, served_model, route_latency_ms = _call_gemini_compatible(
                            messages=request.messages,
                            model_name="gemini-code",
                            timeout_sec=timeout_sec,
                            temperature=request.temperature or 0.7,
                            max_tokens=request.max_tokens,
                        )
                        route_provider = "gemini"
                        route_path = "local_then_gemini"
                    else:
                        raise last_error

            # レスポンスの妥当性チェック
            if not isinstance(response_text, str):
                raise TypeError(f"Expected str response, got {type(response_text).__name__}")
            if not response_text or response_text.strip() == "":
                append_engine_log("[API] Warning: Empty response from model")
            else:
                append_engine_log(
                    f"[API] model response: {len(response_text)} chars "
                    f"(served_model={served_model}, provider={route_provider})"
                )
            append_engine_log(
                f"[API] route_summary provider={route_provider} route={route_path} "
                f"latency_ms={route_latency_ms} retry_count={retry_count} "
                f"fallback_reason={fallback_reason or 'none'}"
            )
        except requests.exceptions.ConnectionError as local_error:
            error_text = f"Connection error: Could not reach Ollama at http://localhost:11434/api. Make sure Ollama service is running."
            append_engine_log(f"[API] Connection error: {error_text} - Details: {str(local_error)}")
            response_text = ""
            error_text = error_text  # Keep error for finish_reason
        except requests.exceptions.Timeout as local_error:
            error_text = f"Timeout error: Model response took longer than {timeout_sec}s. Please try again with a larger timeout."
            append_engine_log(f"[API] Timeout error: {error_text} - Details: {str(local_error)}")
            response_text = ""
        except requests.exceptions.HTTPError as local_error:
            status_code = local_error.response.status_code if hasattr(local_error.response, 'status_code') else 'unknown'
            error_text = f"HTTP error from Ollama (status {status_code}): {str(local_error)}"
            append_engine_log(f"[API] HTTP error: {error_text}")
            response_text = ""
        except json.JSONDecodeError as local_error:
            error_text = f"JSON decode error from model response: {str(local_error)}"
            append_engine_log(f"[API] JSON decode error: {error_text}")
            response_text = ""
        except TypeError as local_error:
            error_text = f"Response type error: {str(local_error)}"
            append_engine_log(f"[API] Type error: {error_text}")
            response_text = ""
        except Exception as local_error:
            import traceback
            error_text = f"Unexpected model error: {type(local_error).__name__}: {str(local_error)}"
            append_engine_log(f"[API] Unexpected error: {error_text}")
            append_engine_log(f"[API] Traceback: {traceback.format_exc()}")
            response_text = ""
        
        # OpenAI 互換レスポンスの構築
        completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        created_timestamp = int(time_module.time())
        
        # エラーの有無を判定
        finish_reason = "stop" if not error_text else "error"
        final_content = response_text if response_text else (error_text or "No response from model")
        
        try:
            prompt_tokens = len(input_text.split()) if input_text else 0
            completion_tokens = len(final_content.split()) if final_content else 0
            total_tokens = prompt_tokens + completion_tokens

            if request.stream:
                # OpenAI-compatible SSE stream: role chunk -> content chunk -> finish chunk -> [DONE]
                import json as _json

                def _event_stream():
                    role_chunk = {
                        "id": completion_id,
                        "object": "chat.completion.chunk",
                        "created": created_timestamp,
                        "model": served_model,
                        "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}],
                    }
                    yield f"data: {_json.dumps(role_chunk, ensure_ascii=False)}\n\n"

                    content_chunk = {
                        "id": completion_id,
                        "object": "chat.completion.chunk",
                        "created": created_timestamp,
                        "model": served_model,
                        "choices": [{"index": 0, "delta": {"content": final_content}, "finish_reason": None}],
                    }
                    yield f"data: {_json.dumps(content_chunk, ensure_ascii=False)}\n\n"

                    finish_chunk = {
                        "id": completion_id,
                        "object": "chat.completion.chunk",
                        "created": created_timestamp,
                        "model": served_model,
                        "choices": [{"index": 0, "delta": {}, "finish_reason": finish_reason}],
                        "usage": {
                            "prompt_tokens": prompt_tokens,
                            "completion_tokens": completion_tokens,
                            "total_tokens": total_tokens,
                        },
                    }
                    yield f"data: {_json.dumps(finish_chunk, ensure_ascii=False)}\n\n"
                    yield "data: [DONE]\n\n"

                append_engine_log(f"[API] chat_completions streaming: {completion_id} (finish_reason={finish_reason})")
                return StreamingResponse(
                    _event_stream(),
                    media_type="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache",
                        "Connection": "keep-alive",
                        "X-Accel-Buffering": "no",
                    },
                )

            result = ChatResponse(
                id=completion_id,
                object="chat.completion",
                created=created_timestamp,
                model=served_model,
                choices=[
                    ChatChoice(
                        index=0,
                        message=ChatMessage(
                            role="assistant",
                            content=final_content
                        ),
                        finish_reason=finish_reason
                    )
                ],
                usage=ChatUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens
                )
            )

            append_engine_log(f"[API] chat_completions returning: {result.id} (finish_reason={finish_reason})")
            return result
        except Exception as serialization_error:
            error_msg = f"Failed to serialize chat response: {str(serialization_error)}"
            append_engine_log(f"[API] Serialization error: {error_msg}")
            # フォールバック: より簡潔なレスポンスを返す
            return ChatResponse(
                id=completion_id,
                object="chat.completion",
                created=created_timestamp,
                model=model_name,
                choices=[
                    ChatChoice(
                        index=0,
                        message=ChatMessage(
                            role="assistant",
                            content="Internal error: Failed to process response. Please try again."
                        ),
                        finish_reason="error"
                    )
                ],
                usage=ChatUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)
            )
    
    except Exception as e:
        error_msg = f"Chat completion failed: {str(e)}"
        append_engine_log(f"[API] chat_completions error: {error_msg}")
        
        import traceback
        append_engine_log(f"[API] traceback: {traceback.format_exc()}")
        
        completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        created_timestamp = int(time_module.time())
        
        # エラーレスポンスを返す
        try:
            return ChatResponse(
                id=completion_id,
                object="chat.completion",
                created=created_timestamp,
                model=request.model or "unknown",
                choices=[
                    ChatChoice(
                        index=0,
                        message=ChatMessage(
                            role="assistant",
                            content=f"Error: {error_msg}"
                        ),
                        finish_reason="error"
                    )
                ],
                usage=ChatUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)
            )
        except Exception as fallback_error:
            append_engine_log(f"[API] Failed to return error response: {str(fallback_error)}")
            raise HTTPException(
                status_code=500,
                detail=f"Chat completion error: {error_msg}"
            )
        
        return ChatResponse(
            id=completion_id,
            object="chat.completion",
            created=created_timestamp,
            model=request.model or "nostall",
            choices=[
                ChatChoice(
                    index=0,
                    message=ChatMessage(
                        role="assistant",
                        content=f"Error: {error_msg}"
                    ),
                    finish_reason="error"
                )
            ],
            usage=ChatUsage(
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0
            )
        )



@app.get("/")
def root() -> Dict[str, str]:
    """
    ルートエンドポイント
    
    Returns:
        API情報
    """
    return {
        "name": "NoStall API",
        "version": "1.0.0",
        "description": "NoStall Daemon API Server",
        "endpoints": {
            "health": "/api/health",
            "status": "/api/status",
            "config": "/api/config",
            "minis-status": "/api/minis/status",
            "minis-check-anomalies": "/api/minis/check-anomalies",
            "send-summary": "/api/send-summary",
            "dashboard": "/dashboard",
            "dashboard-image": "/api/dashboard/image",
            "dashboard-generate": "/api/dashboard/generate",
            "nostall-query": "/v1/nostall/query"
        }
    }


# ============================================================================
# メインエントリーポイント
# ============================================================================
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("NoStall API Server を起動します...")
    print(f"スクリプトディレクトリ: {script_dir}")
    print(f"プロジェクトルート: {project_root}")
    print("=" * 60)
    
    # サーバーを起動
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )
