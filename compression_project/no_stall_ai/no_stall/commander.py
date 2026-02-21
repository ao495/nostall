"""
commander.py
NoStall Commander - Full Commander Engine

FastAPI HTTP Server + Clarify/Commit Pipeline + Hub Integration
"""
import sys
import os
import json
import time
import logging
import requests
import httpx
import uuid
import subprocess
import threading
import platform
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple, TYPE_CHECKING
from datetime import datetime, timezone
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException, Request, Body
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import random

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]  # compression_project（浅い方から見ると2階層上）
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# ParallelDispatcherのインポート（オプション）
# parallel_dispatch.pyは同じ階層（no_stall/）に移動されたため、相対インポートを使用
try:
    from .parallel_dispatch import ParallelDispatcher
    PARALLEL_DISPATCHER_AVAILABLE = True
except ImportError:
    # フォールバック: 絶対インポートを試す
    try:
        from no_stall_ai.no_stall.parallel_dispatch import ParallelDispatcher
        PARALLEL_DISPATCHER_AVAILABLE = True
    except ImportError:
        PARALLEL_DISPATCHER_AVAILABLE = False
        # インポート失敗時はNoneを設定
        ParallelDispatcher = None

# ====== Logger Setup (早期初期化) ======
# logger は他のインポートや初期化で使用されるため、早期に定義する
# 安全ブロック: 多重 import や uvicorn reload でクラッシュしないようにする
logger = logging.getLogger("commander")
if not logger.handlers:
    logger.setLevel(logging.INFO)

# ParallelDispatcherのインポート失敗をログに記録
if not PARALLEL_DISPATCHER_AVAILABLE:
    logger.warning("[Commander] ParallelDispatcher not available, running without parallel dispatch")

# RoutingConfig のインポート
# routing_config.pyは同じ階層（no_stall/）に移動されたため、相対インポートを使用
try:
    from .routing_config import RoutingConfig
except ImportError:
    # フォールバック: 絶対インポートを試す
    try:
        from no_stall_ai.no_stall.routing_config import RoutingConfig
    except ImportError:
        logger.warning("[Commander] RoutingConfig not available")
        RoutingConfig = None

# Context Injector のインポート（意味の安定炉）
try:
    from no_stall_ai.no_stall.context_injector import (
        build_context_bundle,
        drift_score,
        inject_hint,
        ContextBundle
    )
    CONTEXT_INJECTOR_AVAILABLE = True
except ImportError:
    CONTEXT_INJECTOR_AVAILABLE = False
    logger.warning("[Commander] context_injector not available, running without context injection")

# Drift Regularizer のインポート（Multi-Clarify Projection）
try:
    from no_stall_ai.no_stall.drift_regularizer import (
        compute_projection_drift,
        DriftReport
    )
    DRIFT_REGULARIZER_AVAILABLE = True
except ImportError:
    DRIFT_REGULARIZER_AVAILABLE = False
    logger.warning("[Commander] drift_regularizer not available, running without drift regularization")

# Depth Loop Engine のインポート
try:
    from no_stall_ai.no_stall.depth_loop import (
        estimate_task_difficulty,
        select_depth_plan,
        run_depth_loop,
        DepthPlan
    )
    DEPTH_LOOP_AVAILABLE = True
except ImportError:
    DEPTH_LOOP_AVAILABLE = False
    logger.warning("[Commander] depth_loop not available, running without depth loop engine")

# Depth Policy のインポート（Auto Depth Loop）
try:
    from no_stall_ai.no_stall.depth_policy import DepthPolicy, DepthContext
    DEPTH_POLICY_AVAILABLE = True
except ImportError:
    DEPTH_POLICY_AVAILABLE = False
    logger.warning("[Commander] depth_policy not available, running without auto depth policy")
    DepthPolicy = None
    DepthContext = None

# MetaFluxRouter のインポート（Aggregator連携ルーター）
try:
    from no_stall_ai.no_stall.meta_flux_router import MetaFluxRouter
    META_FLUX_ROUTER: Optional[MetaFluxRouter] = MetaFluxRouter()
    logger.info("[Commander] MetaFluxRouter initialized")
except Exception as e:
    META_FLUX_ROUTER = None
    logger.warning(f"[Commander] MetaFluxRouter not available: {e}")

# Structure-aware selection adapter（MiniFactory + A*）
try:
    from no_stall_ai.no_stall.structure_selection_adapter import select_best_status_mini_id
    STRUCTURE_SELECTION_AVAILABLE = True
except Exception:
    select_best_status_mini_id = None
    STRUCTURE_SELECTION_AVAILABLE = False
    logger.warning("[Commander] structure_selection_adapter not available")

try:
    from no_stall_ai.no_stall.strategy.mode_router import select_structure_strategy_mode
    MODE_ROUTER_AVAILABLE = True
except Exception:
    select_structure_strategy_mode = None
    MODE_ROUTER_AVAILABLE = False
    logger.warning("[Commander] mode_router not available")

# 未来読みOSの統合（FutureReadingCommander）
try:
    # nostall-cursor ディレクトリをパスに追加
    nostall_cursor_path = Path(__file__).resolve().parents[2] / "nostall-cursor"
    if str(nostall_cursor_path) not in sys.path:
        sys.path.insert(0, str(nostall_cursor_path))
    
    from nostall.commander_integration import FutureReadingCommander
    FUTURE_READING_AVAILABLE = True
    logger.info("[Commander] FutureReadingCommander import successful")
except ImportError as e:
    FUTURE_READING_AVAILABLE = False
    FutureReadingCommander = None
    logger.warning(f"[Commander] FutureReadingCommander not available: {e}, running without future reading")
except Exception as e:
    FUTURE_READING_AVAILABLE = False
    FutureReadingCommander = None
    logger.warning(f"[Commander] FutureReadingCommander initialization error: {e}")

# ====== CONFIG ======
# 未来読みOSのインスタンス
future_commander = None
if FUTURE_READING_AVAILABLE and FutureReadingCommander:
    try:
        future_commander = FutureReadingCommander(
            variability_window=10,
            future_score_threshold=0.6
        )
        
        # 観測ロガーを有効化（FutureScore観測用）
        try:
            # nostall-cursor ディレクトリをパスに追加
            nostall_cursor_path = Path(__file__).resolve().parents[2] / "nostall-cursor"
            if str(nostall_cursor_path) not in sys.path:
                sys.path.insert(0, str(nostall_cursor_path))
            
            from nostall.future_score.observation_logger import get_logger
            observation_logger = get_logger()
            future_commander.set_observation_logger(observation_logger)
            logger.info("[Commander] FutureScore observation logger enabled")
        except Exception as e:
            logger.warning(f"[Commander] Failed to enable observation logger: {e}, continuing without observation logging")
        
        logger.info("[Commander] FutureReadingCommander initialized")
    except Exception as e:
        future_commander = None
        logger.warning(f"[Commander] Failed to initialize FutureReadingCommander: {e}")

HUB_API_URL = "http://127.0.0.1:8100"
NANO_CORE_URL = "http://127.0.0.1:8401"
MICRO_CORE_URL = "http://127.0.0.1:8402"
STRESS_HARNESS_URL = "http://127.0.0.1:8403"
PATCH_MINI_URL = "http://127.0.0.1:8404"
BOOT_FLOW_URL = "http://127.0.0.1:8405"
QA_MINI_URL = "http://127.0.0.1:8406"
GUARD_MINI_URL = "http://127.0.0.1:8407"
META_AUDIT_URL = "http://127.0.0.1:8408"
EXECUTION_MINI_URL = "http://127.0.0.1:8409"
VERIFIER_MINI_URL = "http://127.0.0.1:8410"
REFLECT_MINI_URL = "http://127.0.0.1:8411"
REASONING_LOG_URL = "http://127.0.0.1:8310"
ERROR_DETECT_URL = "http://127.0.0.1:8312"
AGGREGATOR_MINI_URL = "http://127.0.0.1:8320"
GITHUB_MINI_URL = "http://127.0.0.1:8412"
FIX_MINI_URL = "http://127.0.0.1:8302"
RECOVERY_ANALYZER_MINI_URL = "http://127.0.0.1:8330"
AUTO_HEAL_MINI_URL = "http://127.0.0.1:8340"
COMMANDER_PORT = 8200
MAX_RETRIES = 3
RETRY_DELAY_SEC = 1.0
CURSOR_CONTEXT_MINI_URL = os.environ.get("CURSOR_CONTEXT_MINI_URL", "http://127.0.0.1:8400/generate")
CURSOR_SEND_URL = os.environ.get("CURSOR_SEND_URL", "http://127.0.0.1:8401/send")

# ====== ELO/Synergy状態管理（Hub APIと同期） ======
elo_ratings: Dict[str, float] = {}  # mini_id -> ELO rating
pair_synergy_map: Dict[str, Dict[str, float]] = {}  # mini_a -> mini_b -> synergy_value

# ====== Answer Pool（回答統合システム） ======
try:
    from .answer_pool import get_answer_pool
    ANSWER_POOL_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.answer_pool import get_answer_pool
        ANSWER_POOL_AVAILABLE = True
    except ImportError:
        ANSWER_POOL_AVAILABLE = False
        logger.warning("[Commander] Answer Pool not available")
        get_answer_pool = None

# ====== Flux Integration Core（回答統合アルゴリズム） ======
try:
    from .flux_integration_core import FluxIntegrationCore
    FLUX_INTEGRATION_AVAILABLE = True
    _flux_integration = FluxIntegrationCore()
except ImportError:
    try:
        from no_stall_ai.no_stall.flux_integration_core import FluxIntegrationCore
        FLUX_INTEGRATION_AVAILABLE = True
        _flux_integration = FluxIntegrationCore()
    except ImportError:
        FLUX_INTEGRATION_AVAILABLE = False
        logger.warning("[Commander] Flux Integration Core not available")
        _flux_integration = None

# プロジェクトルート推定
PROJECT_ROOT = Path(__file__).resolve().parents[2]  # compression_project（浅い方から見ると2階層上）
ROUTING_CONFIG_PATH = PROJECT_ROOT / "config" / "routing_profiles.json"

STRIPE_MINI_ROOT = Path(r"C:\Users\kuron\stripe_mini")
if STRIPE_MINI_ROOT.exists() and str(STRIPE_MINI_ROOT) not in sys.path:
    sys.path.insert(0, str(STRIPE_MINI_ROOT))

try:
    from stripe_mini.mini_core.license_manager import LicenseManager

    LICENSE_MANAGER_AVAILABLE = True
except ImportError:
    LicenseManager = None
    LICENSE_MANAGER_AVAILABLE = False

LICENSE_FILE = STRIPE_MINI_ROOT / "data" / "licenses.json"
KEY_FILE = STRIPE_MINI_ROOT / "data" / "current_license.txt"
LICENSE_FILE.parent.mkdir(parents=True, exist_ok=True)


def check_license_on_startup() -> Dict[str, Any]:
    """Validate local license before Commander actually runs."""
    if not LICENSE_MANAGER_AVAILABLE:
        logger.warning("[License] LicenseManager module unavailable")
        return {"status": "unavailable"}

    if not KEY_FILE.exists():
        logger.info("[License] No local license key file found (limited mode)")
        return {"status": "no_key"}

    key = KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        logger.info("[License] License key file is empty (limited mode)")
        return {"status": "no_key"}

    lm = LicenseManager(str(LICENSE_FILE))
    result = lm.verify_license(key)

    logger.info(f"[LicenseCheck] {result}")
    if not result.get("valid", False):
        logger.warning("❌ License invalid or expired → entering limited mode")
        return {"status": "invalid", "data": result}

    logger.info("✅ License valid.")
    return {"status": "valid", "data": result}

# Auto Locate機能のインポート（ProjectMap Mini連携）
try:
    from .commander.auto_locate import (
        locate_file,
        locate_multiple,
        get_file_content,
        resolve_target_file
    )
    AUTO_LOCATE_AVAILABLE = True
    logger.info("[Commander] Auto locate feature enabled")
except ImportError:
    try:
        from no_stall_ai.no_stall.commander.auto_locate import (
            locate_file,
            locate_multiple,
            get_file_content,
            resolve_target_file
        )
        AUTO_LOCATE_AVAILABLE = True
        logger.info("[Commander] Auto locate feature enabled (absolute import)")
    except ImportError:
        AUTO_LOCATE_AVAILABLE = False
        logger.warning("[Commander] Auto locate feature not available")
        # ダミー関数を定義
        def locate_file(name: str, ext: str = ".py"):
            return None
        def locate_multiple(name: str, ext: str = ".py", limit: int = 5):
            return []
        def get_file_content(file_name: str, ext: str = ".py"):
            return None
        def resolve_target_file(operation: str, user_text: str):
            return None

# RoutingConfig の初期化
if RoutingConfig is not None:
    routing_config = RoutingConfig(ROUTING_CONFIG_PATH)
else:
    # RoutingConfigが利用できない場合はNoneを設定（後でエラーになる）
    routing_config = None
    logger.warning("[Commander] RoutingConfig not available, some features may not work")

# Depth Policy の初期化（Auto Depth Loop）
if DEPTH_POLICY_AVAILABLE and DepthPolicy is not None:
    depth_policy = DepthPolicy()
    logger.info("[Commander] DepthPolicy initialized")
else:
    depth_policy = None
    logger.warning("[Commander] DepthPolicy not available")

def get_active_profile_name() -> str:
    """
    今後、クエリパラメータやヘッダで切り替えたいときに
    共通で触れるように一箇所にまとめておく。
    今はひとまず "default" 固定。
    """
    return "default"


def invoke_cursor_context_mini(goal: str, context: str, action: str) -> dict | None:
    """Call CursorContextMini to format the prompt payload."""
    payload = {"goal": goal, "context": context, "action": action}
    try:
        res = requests.post(CURSOR_CONTEXT_MINI_URL, json=payload, timeout=3)
        res.raise_for_status()
        return res.json()
    except Exception as exc:
        logger.warning(f"[Commander] CursorContextMini call failed: {exc}")
        return None


def log_reasoning(
    mini_name: str,
    task: str,
    input_data: Any = None,
    result: Any = None,
    context: Optional[Dict[str, Any]] = None
) -> None:
    """
    Miniの思考トレースをReasoningLogMiniに送信
    
    Args:
        mini_name: Miniの名前（例: "ClarifyMini", "MetaAuditMini"）
        task: 実行タスク名（例: "adaptive_audit_check"）
        input_data: 入力データ（任意）
        result: 実行結果（任意）
        context: 追加コンテキスト（任意）
    """
    try:
        # 結果からdecisionとoutcomeを抽出
        decision = None
        outcome = None
        
        if result is not None:
            if isinstance(result, dict):
                decision = result.get("decision") or result.get("status")
                outcome = result.get("outcome") or result.get("result")
            elif hasattr(result, "decision"):
                decision = getattr(result, "decision", None)
            elif hasattr(result, "status"):
                outcome = getattr(result, "status", None)
            else:
                decision = str(result)[:200]  # 長すぎる場合は切り詰め
        
        # トレースデータを構築
        trace = {
            "mini": mini_name,
            "task": task,
            "input": input_data,
            "decision": decision,
            "outcome": outcome,
            "context": context or {}
        }
        
        # ReasoningLogMiniに送信（非同期、エラーは無視）
        requests.post(
            f"{REASONING_LOG_URL}/reasoning/log",
            json=trace,
            timeout=3
        )
        
    except Exception as e:
        # ログ記録の失敗はシステム全体に影響を与えないように警告のみ
        logger.debug(f"[Commander] Failed to send reasoning trace: {e}")


# ====== Request Models ======
# Request Models を早期に定義（他の関数で使用されるため）
class CommanderRunRequest(BaseModel):
    """Commander実行リクエスト"""
    text: str
    operation: str = "summarize"
    clarify_answers: Optional[Dict[str, str]] = None
    source: Optional[str] = "direct"  # "direct", "shadow_proxy", "shadow_sync"
    options: Optional[Dict[str, Any]] = None
    # ユーザー指定で深度を明示的に変えたいときに使う（なければ自動判定）
    depth: Optional[int] = None
    global_goal: Optional[str] = None


def call_cursor(prompt: str) -> dict:
    """Send the prompt synchronously to Cursor (via /send)."""
    if not prompt:
        return {"status": "error", "error": "cursor_prompt missing"}
    try:
        resp = requests.post(CURSOR_SEND_URL, json={"prompt": prompt}, timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        logger.warning(f"[Commander] call_cursor failed: {exc}")
        return {"status": "error", "error": str(exc)}


def finalize_commander_response(
    payload: Dict[str, Any],
    request: CommanderRunRequest,
    cursor_context: Dict[str, str],
) -> JSONResponse:
    response_payload = dict(payload)
    response_payload["cursor_result"] = call_cursor(cursor_context.get("cursor_prompt", ""))
    return JSONResponse(content=response_payload, media_type="application/json; charset=utf-8")

def extract_cursor_context(mini_result: Optional[dict], global_goal: Optional[str]) -> Dict[str, str]:
    """Normalize cursor context data, using fallbacks when inputs are missing."""
    fallback_goal = global_goal or "目的なし"
    context = (mini_result or {}).get("context", "")
    action = (mini_result or {}).get("action", "")
    cursor_prompt = (mini_result or {}).get("cursor_prompt", "")
    if not cursor_prompt:
        cursor_prompt = "\n\n".join(
            [
                "# 目的",
                fallback_goal,
                "# 現状",
                context or "情報なし",
                "# 次の作業",
                action or "未設定",
            ]
        )
    return {
        "goal": fallback_goal,
        "context": context,
        "action": action,
        "cursor_prompt": cursor_prompt,
    }

# ディレクトリ設定
LOG_DIR = Path(__file__).resolve().parents[1] / "logs"  # no_stall_ai フォルダ配下（浅い方から見ると1階層上）
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"
LOG_FILE = LOG_DIR / "commander.log"
PDCA_LOG_FILE = REPORTS_DIR / "commander_cycles.jsonl"
PIPELINE_METRICS_FILE = LOG_DIR / "pipeline_metrics.jsonl"

# ====== Zero-Token Router のインポート ======
try:
    from .commander_zero_token import ZeroTokenRouter
    from .zero_token_types import ZeroTokenRequest, ZeroTokenResponse, ZeroTokenRouteResult
    from .multi_commander_router import MultiCommanderRouter
    ZERO_TOKEN_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.commander_zero_token import ZeroTokenRouter
        from no_stall_ai.no_stall.zero_token_types import ZeroTokenRequest, ZeroTokenResponse, ZeroTokenRouteResult
        ZERO_TOKEN_AVAILABLE = True
    except ImportError:
        ZERO_TOKEN_AVAILABLE = False

# ZeroTokenRouterV2 のインポート（オプション）
try:
    from .zero_token_v2 import ZeroTokenRouterV2
    ZERO_TOKEN_V2_AVAILABLE = True
except ImportError:
    try:
        from no_stall_ai.no_stall.zero_token_v2 import ZeroTokenRouterV2
        ZERO_TOKEN_V2_AVAILABLE = True
    except ImportError:
        ZERO_TOKEN_V2_AVAILABLE = False
        ZeroTokenRouterV2 = None
        logger.warning("[Commander] Zero-Token Router not available")

# ====== FastAPI App ======
app = FastAPI(title="NoStall Commander", version="1.0.0")

# ====== Zero-Token Router インスタンス ======
_zero_token_router: Optional[ZeroTokenRouter] = None


# ====== 例外ハンドラー（ErrorDetectMini連携） ======
import traceback

@app.exception_handler(Exception)
async def handle_exception(request: Request, exc: Exception):
    """
    全例外をキャッチしてErrorDetectMiniに送信
    """
    try:
        # トレースバックを取得
        tb = traceback.format_exc()
        error_msg = str(exc)
        
        # ErrorDetectMiniにエラーレポートを送信（非同期、エラーは無視）
        try:
            requests.post(
                f"{ERROR_DETECT_URL}/error/report",
                json={
                    "source": "Commander",
                    "error": error_msg,
                    "traceback": tb,
                    "mode": "safe",  # デフォルトは安全モード
                    "context": {
                        "path": str(request.url.path),
                        "method": request.method,
                        "client": request.client.host if request.client else None
                    }
                },
                timeout=3
            )
        except Exception as e:
            logger.debug(f"[Commander] Failed to send error report to ErrorDetectMini: {e}")
        
        # AutoHealMiniに通知（治癒サイクルを即座にトリガー）
        # エラー発生時は、AutoHealMiniが異常を検知している可能性があるので
        # 1回のサイクルを手動実行して、即座に対応させる
        try:
            _auto_heal_client.trigger_cycle()
        except Exception as e:
            logger.debug(f"[Commander] Failed to trigger AutoHealMini cycle: {e}")
        
        # 元の例外をログに記録
        logger.error(f"[Commander] Unhandled exception: {error_msg}", exc_info=True)
        
        # エラーレスポンスを返す
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "detail": "Internal server error",
                "error": error_msg
            }
        )
    except Exception as e:
        # 例外ハンドラー内でエラーが発生した場合
        logger.critical(f"[Commander] Critical error in exception handler: {e}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "detail": "Critical internal server error"
            }
        )


commander_state = {
    "license_status": "valid",
    "limited_mode": False,
    "last_event": "startup",
    "expire_at": "N/A",
    "auto_heal": True,
    "heal_logs": [],
}


def set_limited_mode(enabled: bool, event: str = "unknown", expire_at: str = "N/A"):
    commander_state["limited_mode"] = enabled
    commander_state["license_status"] = "revoked" if enabled else "valid"
    commander_state["last_event"] = event
    if expire_at:
        commander_state["expire_at"] = expire_at
    mode = "LIMITED" if enabled else "NORMAL"
    logger.warning(f"[Commander] 🔒 Mode switched to {mode}")


def restart_minis():
    try:
        logger.info("[AutoHeal] Restarting all minis ...")
        subprocess.Popen(["python", "no_stall_ai/no_stall/mini_manager.py", "restart-all"])
        log_msg = f"{time.strftime('%H:%M:%S')} ✅ Auto-Heal restart triggered"
        commander_state["heal_logs"].append(log_msg)
        commander_state["heal_logs"] = commander_state["heal_logs"][-5:]
        logger.info("[AutoHeal] Triggered mini_manager restart-all")
        logger.info(f"[AutoHeal] Logged: {log_msg}")
    except Exception as exc:
        err = f"{time.strftime('%H:%M:%S')} ❌ Error: {exc}"
        commander_state["heal_logs"].append(err)
        commander_state["heal_logs"] = commander_state["heal_logs"][-5:]
        logger.error(f"[AutoHeal] Error restarting minis: {exc}")
        logger.error(f"[AutoHeal] Logged: {err}")


@app.middleware("http")
async def license_guard(request, call_next):
    path = request.url.path
    if (
        commander_state["limited_mode"]
        and path.startswith("/commander/")
        and path != "/commander/license_update"
        and path != "/health"
    ):
        return JSONResponse(
            {"status": "denied", "reason": "License revoked (Limited mode)", "mode": commander_state},
            status_code=403,
        )
    response = await call_next(request)
    return response


@app.post("/commander/license_update")
async def license_update(request: Request) -> Dict[str, Any]:
    payload = await request.json()
    event_type = payload.get("event", "unknown")
    data = payload.get("data", {})
    logger.info(f"[Commander] License event received: {event_type} {data}")
    if event_type == "license_revoked":
        set_limited_mode(True, event_type, data.get("expire_at", "N/A"))
        logger.warning("🔒 License revoked – forced limited mode.")
    elif event_type in {"license_created", "license_extended"}:
        set_limited_mode(False, event_type, data.get("expire_at"))
        logger.info("🟢 License extended successfully." if event_type == "license_extended" else "✨ New license activated.")
        if commander_state.get("auto_heal"):
            threading.Thread(target=restart_minis, daemon=True).start()
    return {"status": "ok"}


@app.get("/commander/state")
async def commander_state_endpoint() -> Dict[str, Any]:
    return commander_state

# ====== Health Check Endpoint ======
@app.get("/health")
async def health():
    """ヘルスチェックエンドポイント"""
    return {"status": "ok", "service": "commander"}

# UTF-8 エンコーディングを保証するためのミドルウェア
@app.middleware("http")
async def ensure_utf8_encoding(request, call_next):
    """レスポンスのUTF-8エンコーディングを保証"""
    response = await call_next(request)
    if isinstance(response, JSONResponse):
        # JSONResponse は既にUTF-8をサポートしているが、明示的に設定
        response.headers["Content-Type"] = "application/json; charset=utf-8"
    return response

# Dashboard統合
try:
    from no_stall_ai.no_stall.dashboard.api_routes import router as dashboard_router
    app.include_router(dashboard_router)
    logger.info("[Commander] Dashboard routes mounted at /dashboard")
except ImportError as e:
    logger.warning(f"[Commander] Dashboard not available: {e}")

# Cluster Management統合
try:
    from fastapi import APIRouter
    from cluster_manager.health_monitor import check_cluster_health
    from cluster_manager.auto_repair import AutoRepair
    
    cluster_router = APIRouter(prefix="/cluster", tags=["cluster"])
    
    @cluster_router.get("/health")
    async def cluster_health():
        """クラスタ全体のヘルスチェック実行"""
        try:
            health = check_cluster_health()
            return {
                "status": "ok",
                "hub_ok": health.hub_ok,
                "commander_ok": health.commander_ok,
                "minis_count": len(health.minis),
                "issues_count": len(health.issues),
                "issues": health.issues[:10],  # 最大10件
                "depth_mismatches": health.depth_mismatches,
                "missing_required": health.missing_required
            }
        except Exception as e:
            logger.error(f"[Commander] Cluster health check failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @cluster_router.post("/repair")
    async def cluster_repair():
        """Auto-Repair を1回実行（Log & Health統合版）"""
        try:
            repair_engine = AutoRepair()
            # 通常の修復
            actions = repair_engine.repair_all()
            # Log & Healthによる追加修復
            insight_actions = repair_engine.repair_with_insights()
            all_actions = actions + insight_actions
            return {
                "status": "ok",
                "actions_count": len(all_actions),
                "actions": [
                    {
                        "action_type": a.action_type,
                        "mini_id": a.mini_id,
                        "reason": a.reason,
                        "success": a.success,
                        "error": a.error
                    }
                    for a in all_actions
                ]
            }
        except Exception as e:
            logger.error(f"[Commander] Cluster repair failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @cluster_router.post("/evolve")
    async def cluster_evolve():
        """Auto-Evolution を1回実行"""
        try:
            from cluster_manager.evolution_engine import EvolutionEngine
            engine = EvolutionEngine()
            actions = engine.evolution_cycle()
            return {
                "status": "ok",
                "message": "evolution cycle completed",
                "actions": {
                    "restarted": actions.get("restarted", []),
                    "spawned": actions.get("spawned", []),
                    "marked_idle": actions.get("marked_idle", [])
                }
            }
        except Exception as e:
            logger.error(f"[Commander] Cluster evolution failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    app.include_router(cluster_router)
    logger.info("[Commander] Cluster management routes mounted at /cluster")
except ImportError as e:
    logger.warning(f"[Commander] Cluster management not available: {e}")

# ====== Logger Setup (詳細設定) ======
# logger は既に上で定義済み。ここでハンドラを設定する
LOG_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# 安全ブロック: ハンドラが既に設定されている場合はクリアしない（reload 対策）
if logger.handlers:
    logger.handlers.clear()

file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
file_handler.setLevel(logging.INFO)
file_formatter = logging.Formatter(
    "[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
file_handler.setFormatter(file_formatter)
logger.addHandler(file_handler)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter(
    "[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
console_handler.setFormatter(console_formatter)
logger.addHandler(console_handler)

# ====== ParallelDispatcher Instance ======
# 型ヒントなしの安全版（import失敗時でもNameErrorが発生しない）
_parallel_dispatcher = None

# Input Injectionパイプラインをテストするため、一時的に無効化
# TODO: テスト完了後、環境変数で制御可能にする
# 環境変数で制御可能（デフォルト: False = 有効）
PARALLEL_DISPATCHER_FORCE_DISABLE = os.getenv("FORCE_DISABLE_PARALLEL", "false").lower() == "true"

if PARALLEL_DISPATCHER_AVAILABLE and not PARALLEL_DISPATCHER_FORCE_DISABLE:
    # 環境変数で無効化可能
    parallel_enabled = os.getenv("NOSTALL_PARALLEL", "1") != "0"
    if parallel_enabled and ParallelDispatcher is not None:
        try:
            _parallel_dispatcher = ParallelDispatcher(
                hub_api_url=HUB_API_URL,
                top_k=2,
                timeout_sec=25
            )
            logger.info("[Commander] ParallelDispatcher enabled")
        except Exception as e:
            logger.warning(f"[Commander] Failed to initialize ParallelDispatcher: {e}")
            _parallel_dispatcher = None
    else:
        logger.info("[Commander] ParallelDispatcher disabled (NOSTALL_PARALLEL=0), running in single mode")
else:
    if not PARALLEL_DISPATCHER_AVAILABLE:
        logger.info("[Commander] ParallelDispatcher not available, running in single mode")
    else:
        logger.info("[Commander] ParallelDispatcher disabled (FORCE_DISABLE=True), running in single mode for Input Injection testing")

# ====== Hub API Client ======
def _load_mini_id_mapping() -> Dict[str, Dict[str, str]]:
    """commander_config.jsonからMini ID情報を読み込む"""
    id_mapping = {}
    try:
        from pathlib import Path
        BASE = Path(__file__).resolve().parents[1]
        config_path = BASE / "configs" / "commander_config.json"
        if not config_path.exists():
            config_path = BASE / "commander_config.json"
        
        if config_path.exists():
            import json
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            
            for mini_name, mini_config in config.items():
                if "Mini" in mini_name and isinstance(mini_config, dict):
                    port = mini_config.get("port")
                    service_type = mini_config.get("service_type")
                    instance_id = mini_config.get("instance_id")
                    if port:
                        # portをキーとしてID情報をマッピング
                        id_mapping[str(port)] = {
                            "service_type": service_type,
                            "instance_id": instance_id,
                            "name": mini_name
                        }
                        # mini_nameもキーとして使用可能にする
                        id_mapping[mini_name] = {
                            "service_type": service_type,
                            "instance_id": instance_id,
                            "name": mini_name
                        }
    except Exception as e:
        logger.debug(f"[_load_mini_id_mapping] Failed to load ID mapping: {e}")
    
    return id_mapping


def get_minis_list() -> Dict[str, Any]:
    """Mini一覧を取得（ID情報も含む）"""
    try:
        # commander_config.jsonからID情報を読み込む
        id_mapping = _load_mini_id_mapping()
        
        resp = requests.get(f"{HUB_API_URL}/api/minis/list", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        # ID情報を追加
        if data.get("status") == "ok" and "minis" in data:
            minis_dict = data.get("minis", {})
            for mini_id, mini_info in minis_dict.items():
                if isinstance(mini_info, dict):
                    port = mini_info.get("port", 0)
                    id_info = id_mapping.get(str(port)) or id_mapping.get(mini_id) or {}
                    mini_info["service_type"] = id_info.get("service_type")
                    mini_info["instance_id"] = id_info.get("instance_id")
        
        return data
    except Exception as e:
        logger.error(f"Failed to get minis list: {e}")
        return {"status": "error", "minis": {}}


def _load_mini_id_mapping() -> Dict[str, Dict[str, str]]:
    """commander_config.jsonからMini ID情報を読み込む"""
    id_mapping = {}
    try:
        from pathlib import Path
        BASE = Path(__file__).resolve().parents[1]
        config_path = BASE / "configs" / "commander_config.json"
        if not config_path.exists():
            config_path = BASE / "commander_config.json"
        
        if config_path.exists():
            import json
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            
            for mini_name, mini_config in config.items():
                if "Mini" in mini_name and isinstance(mini_config, dict):
                    port = mini_config.get("port")
                    service_type = mini_config.get("service_type")
                    instance_id = mini_config.get("instance_id")
                    if port:
                        # portをキーとしてID情報をマッピング
                        id_mapping[str(port)] = {
                            "service_type": service_type,
                            "instance_id": instance_id,
                            "name": mini_name
                        }
                        # mini_nameもキーとして使用可能にする
                        id_mapping[mini_name] = {
                            "service_type": service_type,
                            "instance_id": instance_id,
                            "name": mini_name
                        }
    except Exception as e:
        logger.debug(f"[_load_mini_id_mapping] Failed to load ID mapping: {e}")
    
    return id_mapping


def get_minis_status() -> Dict[str, Any]:
    """Miniステータスを取得（Hub API /api/minis/list + NanoCore /status を統合 + ID情報）"""
    try:
        # commander_config.jsonからID情報を読み込む
        id_mapping = _load_mini_id_mapping()
        
        # 正しいHub APIエンドポイントを使用
        resp = requests.get(f"{HUB_API_URL}/api/minis/list", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        # Hub APIのレスポンス形式: {"status": "ok", "count": N, "minis": {...}}
        if data.get("status") != "ok":
            logger.warning(f"[get_minis_status] Hub API returned non-ok status: {data}")
            return {"status": "error", "minis": []}
        
        # minis辞書をリスト形式に変換（既存コードとの互換性のため）
        minis_dict = data.get("minis", {})
        minis = []
        
        # NanoCoreから監視結果を取得（統合）
        nano_monitoring = {}
        try:
            nano_resp = requests.get(f"{NANO_CORE_URL}/status", timeout=3)
            if nano_resp.status_code == 200:
                nano_data = nano_resp.json()
                # 監視結果をmini名とportでマッピング
                for result in nano_data.get("results", []):
                    mini_name = result.get("mini", "")
                    port = result.get("port", 0)
                    key = f"{mini_name}:{port}"
                    nano_monitoring[key] = {
                        "alive": result.get("alive", False),
                        "latency_ms": result.get("latency_ms", -1),
                        "cpu": result.get("cpu", 0.0),
                        "time": result.get("time", ""),
                    }
        except Exception as e:
            logger.debug(f"[get_minis_status] NanoCore監視データ取得失敗（オプション）: {e}")
        
        for mini_id, mini_info in minis_dict.items():
            if isinstance(mini_info, dict):
                # endpointsを構築
                host = mini_info.get("host", "127.0.0.1")
                port = mini_info.get("port", 0)
                base_url = f"http://{host}:{port}"
                
                # Hub APIから取得したendpointsを使用、なければデフォルトを設定
                endpoints = mini_info.get("endpoints", {})
                if not endpoints and port:
                    endpoints = {
                        "task": f"{base_url}/task/execute",
                        "health": f"{base_url}/health"
                    }
                
                # NanoCore監視データを統合（mini_idまたはportでマッチング）
                monitoring = None
                for key, monitor_data in nano_monitoring.items():
                    if str(port) in key or mini_id in key:
                        monitoring = monitor_data
                        break
                
                # ID情報を取得（portまたはmini_idでマッチング）
                id_info = id_mapping.get(str(port)) or id_mapping.get(mini_id) or {}
                
                mini_status = {
                    "mini_id": mini_info.get("mini_id", mini_id),
                    "role": mini_info.get("role", "general_mini"),
                    "depth": mini_info.get("depth", 0),
                    "status": mini_info.get("status", "idle"),
                    "service_type": id_info.get("service_type"),  # ID情報を追加
                    "instance_id": id_info.get("instance_id"),     # ID情報を追加
                    "abilities": mini_info.get("abilities", mini_info.get("capabilities", [])),
                    "endpoints": endpoints,
                    "score": mini_info.get("score", 0.0),
                    "load_score": mini_info.get("load_score", 0.0),
                    "health": mini_info.get("health", "unknown"),
                }
                
                # NanoCore監視データがあれば追加
                if monitoring:
                    mini_status["monitoring"] = monitoring
                    # alive状態に基づいてhealthを更新
                    if not monitoring.get("alive", True):
                        mini_status["health"] = "down"
                    elif monitoring.get("latency_ms", 0) == -1:
                        mini_status["health"] = "unreachable"
                    else:
                        mini_status["health"] = "healthy"
                
                minis.append(mini_status)
        
        logger.debug(f"[get_minis_status] Found {len(minis)} minis from Hub API (NanoCore監視統合)")
        return {"status": "ok", "minis": minis, "nano_core_available": len(nano_monitoring) > 0}
        
    except requests.exceptions.RequestException as e:
        logger.error(f"[get_minis_status] Failed to connect to Hub API: {e}")
        return {"status": "error", "minis": []}
    except Exception as e:
        logger.error(f"[get_minis_status] Unexpected error: {e}")
        return {"status": "error", "minis": []}


def calculate_ambiguity(clarify_result: Dict[str, Any], original_text: str) -> float:
    """
    曖昧度（ambiguity score）を計算（0.0〜1.0）
    
    Clarify結果のタグから算出：
    - 質問数が多い
    - 不明ワードが多い
    - 主語/目的の補完率が高い
    
    Parameters
    ----------
    clarify_result : Dict[str, Any]
        Clarify処理の結果
        - needs_clarify: bool
        - clarified_text: str
        - questions: List[str] (オプション)
    original_text : str
        元のテキスト
    
    Returns
    -------
    float
        曖昧度スコア（0.0〜1.0）
        0.0〜0.3 → 深度0のみ
        0.3〜0.6 → 深度1追加
        0.6〜1.0 → 深度1 + 深度3
    """
    clarified_text = clarify_result.get("clarified_text", original_text)
    needs_clarify = clarify_result.get("needs_clarify", False)
    
    if not needs_clarify:
        return 0.0
    
    # 質問数の取得（questionsリストがある場合はそれを使用、なければテキストから推定）
    questions = clarify_result.get("questions", [])
    if questions:
        question_count = len(questions)
    else:
        # clarified_textに含まれる「？」の数
        question_count = clarified_text.count("？") + clarified_text.count("?")
    
    # 不明ワードの推定（「不明」「未定」「要確認」などのキーワード）
    ambiguity_keywords = [
        "不明", "未定", "要確認", "曖昧", "不確定", "?", "？",
        "どの", "どれ", "いつ", "どこ", "誰", "何",
        "前提不足", "目的不明", "主語不明", "操作曖昧",
        "要検討", "未確定", "未定義", "未指定"
    ]
    keyword_count = sum(1 for kw in ambiguity_keywords if kw in clarified_text)
    
    # 主語/目的の補完率（clarified_textがoriginal_textより長い場合）
    length_ratio = len(clarified_text) / max(len(original_text), 1)
    
    # スコア計算（正規化）
    question_score = min(question_count / 5.0, 1.0)  # 5問以上で1.0
    keyword_score = min(keyword_count / 3.0, 1.0)  # 3個以上で1.0
    length_score = min((length_ratio - 1.0) / 0.5, 1.0) if length_ratio > 1.0 else 0.0  # 50%増で1.0
    
    # 重み付き平均（質問数を重視）
    ambiguity = (question_score * 0.5 + keyword_score * 0.3 + length_score * 0.2)
    return min(max(ambiguity, 0.0), 1.0)


def select_clarify_mini_by_depth(
    depth: int,
    profile_name: str = "default",
) -> Optional[Dict[str, Any]]:
    """
    Depth別のClarify Miniを選択
    
    Parameters
    ----------
    depth : int
        深度（0, 1, 3）
    profile_name : str
        プロファイル名
    
    Returns
    -------
    Optional[Dict[str, Any]]
        選択されたMini情報、見つからない場合はNone
    """
    try:
        status_data = get_minis_status()
        if status_data.get("status") != "ok":
            logger.warning(f"[SelectClarifyDepth:{depth}] Status not ok: {status_data}")
            return None
        
        minis = status_data.get("minis", [])
        
        # Depthとroleでフィルタリング
        depth_minis = [
            m for m in minis
            if m.get("status") == "idle"
            and m.get("role") == "clarify"
            and m.get("depth") == depth
        ]
        
        if not depth_minis:
            logger.warning(f"[SelectClarifyDepth:{depth}] No clarify mini with depth {depth} found")
            return None
        
        # Weightを考慮して選択（depth-aware）
        def score_with_weight(m: Dict[str, Any]) -> float:
            base = float(m.get("score", 0.0) or 0.0)
            mini_id = str(m.get("mini_id", ""))
            weight = routing_config.get_mini_weight(
                mini_id=mini_id,
                profile=profile_name,
                default=1.0,
                role="clarify",
                depth=depth,  # STEP2: depth-aware対応
            )
            if weight <= 0:
                weight = 0.1
            return base * weight
        
        depth_minis_sorted = sorted(depth_minis, key=score_with_weight, reverse=True)
        top_score = score_with_weight(depth_minis_sorted[0])
        top_group = [m for m in depth_minis_sorted if score_with_weight(m) == top_score]
        selected = random.choice(top_group)
        
        logger.info(f"[SelectClarifyDepth:{depth}] Selected: {selected.get('mini_id')}, score={score_with_weight(selected):.3f}")
        return selected
    
    except Exception as e:
        logger.error(f"[SelectClarifyDepth:{depth}] Failed to select clarify mini: {e}", exc_info=True)
        return None


def select_clarify_mini(
    minis: Optional[List[Dict[str, Any]]] = None,
    profile_name: str = "default",
) -> Optional[Dict[str, Any]]:
    """
    Clarify担当Miniを選択する。
    - status == "idle"
    - abilities に "clarify" を含む
    - base_score * mini_weight でソート
    """
    try:
        if minis is None:
            status_data = get_minis_status()
            logger.info(f"[SelectClarify] Status data: {status_data.get('status')}")
            
            if status_data.get("status") != "ok":
                logger.warning(f"[SelectClarify] Status not ok: {status_data}")
                return None
            
            minis = status_data.get("minis", [])
        
        logger.info(f"[SelectClarify] Total minis: {len(minis)}")
        
        candidates: List[Dict[str, Any]] = []
        for m in minis:
            if m.get("status") != "idle":
                continue
            
            # 汎用Mini × 状況依存の役割チェンジ（abilityフィルタリングを緩和）
            # "clarify"を持っている場合は優先、持っていなくても候補に含める
            abilities = m.get("abilities") or []
            ability_bonus = 0.2 if "clarify" in abilities else 0.0
            
            # スコアにabilityボーナスを追加
            score = m.get("score", 0.0) + ability_bonus
            m_with_bonus = {**m, "score": score}
            candidates.append(m_with_bonus)
        
        if not candidates:
            logger.warning(f"[SelectClarify] No clarify mini candidates found. Available minis: {[m.get('mini_id') for m in minis]}")
            return None
        
        def score_with_weight(m: Dict[str, Any]) -> float:
            base = float(m.get("score", 0.0) or 0.0)
            mini_id = str(m.get("mini_id", ""))
            role = m.get("role", "commit")  # デフォルトはcommit
            weight = routing_config.get_mini_weight(
                mini_id=mini_id,
                profile=profile_name,
                default=1.0,
                role=role,
            )
            # 小さすぎると全員0になりがちなので、下限を持たせる
            if weight <= 0:
                weight = 0.1
            return base * weight
        
        # スコア最大のものを選択（同点ならランダム）
        candidates_sorted = sorted(
            candidates,
            key=score_with_weight,
            reverse=True,
        )
        top_score = score_with_weight(candidates_sorted[0])
        top_group = [m for m in candidates_sorted if score_with_weight(m) == top_score]
        selected = random.choice(top_group)
        logger.info(f"[SelectClarify] Selected: {selected.get('mini_id')}, score={score_with_weight(selected):.3f}")
        return selected
    
    except Exception as e:
        logger.error(f"[SelectClarify] Failed to select clarify mini: {e}", exc_info=True)
        return None


def _filter_commit_specialists(minis: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """commit_specialist をフィルタリング"""
    results = []
    for m in minis:
        if m.get("status") != "idle":
            continue
        role = m.get("role")
        abilities = m.get("abilities") or []
        if role == "commit_specialist" and "commit" in abilities:
            results.append(m)
    return results


def _filter_general_committers(minis: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """general committer をフィルタリング（specialist を除外）"""
    results = []
    for m in minis:
        if m.get("status") != "idle":
            continue
        role = m.get("role")
        abilities = m.get("abilities") or []
        if "commit" in abilities and role != "commit_specialist":
            results.append(m)
    return results


def _pick_with_weight(
    minis: List[Dict[str, Any]],
    profile_name: str,
) -> Optional[Dict[str, Any]]:
    """weight を考慮して Mini を選択"""
    if not minis:
        return None
    
    def score_with_weight(m: Dict[str, Any]) -> float:
        base = float(m.get("score", 0.0) or 0.0)
        mini_id = str(m.get("mini_id", ""))
        role = m.get("role", "clarify")  # デフォルトはclarify
        weight = routing_config.get_mini_weight(
            mini_id=mini_id,
            profile=profile_name,
            default=1.0,
            role=role,
        )
        if weight <= 0:
            weight = 0.1
        return base * weight
    
    minis_sorted = sorted(minis, key=score_with_weight, reverse=True)
    top_score = score_with_weight(minis_sorted[0])
    top_group = [m for m in minis_sorted if score_with_weight(m) == top_score]
    return random.choice(top_group)


def select_commit_mini(
    minis: Optional[List[Dict[str, Any]]] = None,
    profile_name: str = "default",
) -> Optional[Dict[str, Any]]:
    """
    Commit担当Miniを選択。2段階 fallback + weight考慮。
    1. commit_specialist から選択
    2. いなければ general committer から選択
    """
    try:
        if minis is None:
            status_data = get_minis_status()
            if status_data.get("status") != "ok":
                logger.warning(f"[SelectCommit] Status not ok: {status_data}")
                return None
            
            minis = status_data.get("minis", [])
        
        logger.info(f"[SelectCommit] Total minis: {len(minis)}")
        
        specialists = _filter_commit_specialists(minis)
        if specialists:
            chosen = _pick_with_weight(specialists, profile_name=profile_name)
            if chosen:
                logger.info(f"[SelectCommit] Selected specialist: {chosen.get('mini_id')}")
                return chosen
        
        general_committers = _filter_general_committers(minis)
        if general_committers:
            chosen = _pick_with_weight(general_committers, profile_name=profile_name)
            if chosen:
                logger.info(f"[SelectCommit] Selected general fallback: {chosen.get('mini_id')}")
                return chosen
        
        logger.warning(f"[SelectCommit] No commit mini candidates found. Available minis: {[m.get('mini_id') for m in minis]}")
        return None
    
    except Exception as e:
        logger.error(f"[SelectCommit] Failed to select commit mini: {e}", exc_info=True)
        return None


def update_mini_score(mini_id: str, success: bool, latency_ms: float):
    """Miniスコアを更新"""
    try:
        resp = requests.post(
            f"{HUB_API_URL}/api/minis/report_metrics",
            json={
                "mini_id": mini_id,
                "success": success,
                "latency_ms": latency_ms
            },
            timeout=5
        )
        resp.raise_for_status()
    except Exception as e:
        logger.warning(f"Failed to update mini score for {mini_id}: {e}")


def send_mini_heartbeat(mini_id: str):
    """Miniハートビートを送信"""
    try:
        resp = requests.post(
            f"{HUB_API_URL}/api/minis/heartbeat",
            json={
                "mini_id": mini_id,
                "status": "active",
                "data": {}
            },
            timeout=2
        )
        resp.raise_for_status()
    except Exception as e:
        logger.debug(f"Failed to send heartbeat for {mini_id}: {e}")


# ====== Recovery Client (FixMini Integration) ======
class RecoveryClient:
    """FixMiniへの復旧リクエストを送信するクライアント"""
    
    def __init__(self, base_url: str = None, analyzer_url: str = None):
        self.base_url = base_url or FIX_MINI_URL
        self.analyzer_url = analyzer_url or RECOVERY_ANALYZER_MINI_URL
        self.session = requests.Session()
    
    def recommend_action(
        self,
        mini: str,
        error_code: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        RecoveryAnalyzerMiniから最適なアクションを推奨してもらう
        
        Parameters
        ----------
        mini : str
            Mini名
        error_code : str
            エラーコード
        context : Optional[Dict[str, Any]]
            追加コンテキスト
        
        Returns
        -------
        Optional[Dict[str, Any]]
            推奨結果、失敗時はNone
        """
        try:
            payload = {
                "mini": mini,
                "error_code": error_code,
            }
            if context:
                payload["context"] = context
            
            resp = self.session.post(
                f"{self.analyzer_url}/analyzer/recommend_action",
                json=payload,
                timeout=5
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") == "ok":
                return data.get("recommendation")
            return None
        except Exception as e:
            logger.debug(f"[RecoveryClient] Failed to get recommendation from AnalyzerMini: {e}")
            return None
    
    def execute(
        self,
        mini: str,
        error_code: str,
        action: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        detected_by: str = "Commander",
        use_analyzer: bool = True
    ) -> Optional[Dict[str, Any]]:
        """
        復旧アクションを実行（AnalyzerMiniの推奨を使用可能）
        
        Parameters
        ----------
        mini : str
            Mini名（例: "ClarifyMini"）
        error_code : str
            エラーコード（例: "PortConflict", "ConnectionRefused"）
        action : Optional[str]
            アクションID（Noneの場合はAnalyzerMiniから推奨を取得）
        context : Optional[Dict[str, Any]]
            アクションに必要なコンテキスト
        detected_by : str
            検出元（デフォルト: "Commander"）
        use_analyzer : bool
            AnalyzerMiniを使用するかどうか（デフォルト: True）
        
        Returns
        -------
        Optional[Dict[str, Any]]
            実行結果、失敗時はNone
        """
        # AnalyzerMiniから最適なアクションを取得
        if use_analyzer and action is None:
            recommendation = self.recommend_action(mini, error_code, context)
            if recommendation:
                action = recommendation.get("action")
                confidence = recommendation.get("confidence", 0.0)
                success_rate = recommendation.get("success_rate", 0.0)
                logger.info(
                    f"[RecoveryClient] AnalyzerMini recommended: action={action}, "
                    f"confidence={confidence:.2f}, success_rate={success_rate:.1f}%"
                )
            else:
                # 推奨が得られない場合はデフォルトアクションを決定
                action = self._get_default_action(error_code)
                logger.warning(
                    f"[RecoveryClient] AnalyzerMini unavailable, using default action: {action}"
                )
        
        if action is None:
            action = self._get_default_action(error_code)
        
        if context is None:
            context = {}
        
        payload = {
            "mini": mini,
            "error_code": error_code,
            "action": action,
            "context": context,
            "detected_by": detected_by,
        }
        try:
            resp = self.session.post(
                f"{self.base_url}/api/recovery/execute",
                json=payload,
                timeout=15
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.exception(f"[RecoveryClient] Failed to call FixMini: {e}")
            return None
    
    def _get_default_action(self, error_code: str) -> str:
        """エラーコードからデフォルトアクションを決定"""
        error_lower = error_code.lower()
        if "port" in error_lower or "10048" in error_code:
            return "kill_process_on_port"
        elif "connection" in error_lower or "refused" in error_lower or "10061" in error_code:
            return "restart_mini_service"
        else:
            return "restart_mini_service"


# グローバルRecoveryClientインスタンス
_recovery_client = RecoveryClient()


# ====== AutoHealMini Integration ======
class AutoHealClient:
    """AutoHealMiniへの接続クライアント"""
    
    def __init__(self, base_url: str = None):
        self.base_url = base_url or AUTO_HEAL_MINI_URL
        self.session = requests.Session()
    
    def get_status(self) -> Optional[Dict[str, Any]]:
        """AutoHealMiniのステータスを取得"""
        try:
            resp = self.session.get(
                f"{self.base_url}/heal/status",
                timeout=3
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.debug(f"[AutoHealClient] Failed to get status: {e}")
            return None
    
    def trigger_cycle(self) -> Optional[Dict[str, Any]]:
        """1回の治癒サイクルを手動実行"""
        try:
            resp = self.session.post(
                f"{self.base_url}/heal/cycle",
                timeout=10
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.debug(f"[AutoHealClient] Failed to trigger cycle: {e}")
            return None
    
    def start_heal(self) -> bool:
        """治癒ループを開始"""
        try:
            resp = self.session.post(
                f"{self.base_url}/heal/start",
                timeout=3
            )
            resp.raise_for_status()
            return resp.json().get("status") == "ok"
        except Exception as e:
            logger.debug(f"[AutoHealClient] Failed to start heal: {e}")
            return False
    
    def stop_heal(self) -> bool:
        """治癒ループを停止"""
        try:
            resp = self.session.post(
                f"{self.base_url}/heal/stop",
                timeout=3
            )
            resp.raise_for_status()
            return resp.json().get("status") == "ok"
        except Exception as e:
            logger.debug(f"[AutoHealClient] Failed to stop heal: {e}")
            return False


# グローバルAutoHealClientインスタンス
_auto_heal_client = AutoHealClient()


def is_port_conflict_error(e: Exception) -> bool:
    """
    ポート競合エラーかどうかを判定
    
    Parameters
    ----------
    e : Exception
        エラーオブジェクト
    
    Returns
    -------
    bool
        ポート競合エラーの場合True
    """
    error_str = str(e).lower()
    error_repr = repr(e).lower()
    
    # Windowsエラーコード
    if "10048" in error_str or "10048" in error_repr:
        return True
    if "address already in use" in error_str:
        return True
    if "port" in error_str and ("conflict" in error_str or "already" in error_str):
        return True
    
    return False


def is_connection_refused_error(e: Exception) -> bool:
    """
    接続拒否エラーかどうかを判定
    
    Parameters
    ----------
    e : Exception
        エラーオブジェクト
    
    Returns
    -------
    bool
        接続拒否エラーの場合True
    """
    error_str = str(e).lower()
    error_repr = repr(e).lower()
    
    # Windowsエラーコード
    if "10061" in error_str or "10061" in error_repr:
        return True
    if "connection refused" in error_str:
        return True
    if "no connection could be made" in error_str:
        return True
    
    return False


# ====== Aggregator Mini Integration ======
def notify_aggregator(
    mini_name: str,
    output: Any,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Aggregator Mini にMini出力を通知
    
    Parameters
    ----------
    mini_name : str
        Mini名
    output : Any
        Miniの出力
    metadata : Optional[Dict[str, Any]]
        メタデータ（success, latency_ms, cost_score など）
    """
    try:
        payload = {
            "mini_name": mini_name,
            "output": output,
            "metadata": metadata or {},
        }
        resp = requests.post(
            f"{AGGREGATOR_MINI_URL}/aggregate",
            json=payload,
            timeout=3
        )
        resp.raise_for_status()
        logger.debug(f"[Aggregator] Notified: {mini_name}")
    except Exception as e:
        logger.warning(f"[Aggregator] Failed to notify {mini_name}: {e}")


def log_mini_score(
    mini_name: str,
    success: bool = True,
    score: Optional[float] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Aggregator Mini にMini結果のスコアを記録
    
    Parameters
    ----------
    mini_name : str
        Mini名
    success : bool
        成功/失敗
    score : Optional[float]
        追加スコア（オプション）
    metadata : Optional[Dict[str, Any]]
        追加メタデータ（オプション）
    """
    try:
        payload = {
            "mini_name": mini_name,
            "success": success,
        }
        if score is not None:
            payload["score"] = score
        if metadata:
            payload["metadata"] = metadata
        
        resp = requests.post(
            f"{AGGREGATOR_MINI_URL}/log_score",
            json=payload,
            timeout=3
        )
        resp.raise_for_status()
        logger.debug(f"[Aggregator] Logged score: {mini_name}, success={success}")
    except Exception as e:
        logger.warning(f"[Aggregator] Failed to log score for {mini_name}: {e}")


def get_next_minis_from_aggregator(
    current_task: Optional[str] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Aggregator Mini から次のMini候補を取得
    
    Parameters
    ----------
    current_task : Optional[str]
        現在のタスク（オプション）
    context : Optional[Dict[str, Any]]
        追加コンテキスト（オプション）
    
    Returns
    -------
    Optional[Dict[str, Any]]
        次のMini候補情報、取得失敗時はNone
    """
    try:
        params = {}
        if current_task:
            params["current_task"] = current_task
        if context:
            import json
            params["context"] = json.dumps(context)
        
        resp = requests.get(
            f"{AGGREGATOR_MINI_URL}/next_step",
            params=params,
            timeout=3
        )
        resp.raise_for_status()
        result = resp.json()
        logger.debug(f"[Aggregator] Got next step: {result.get('recommended_mini')}")
        return result
    except Exception as e:
        logger.warning(f"[Aggregator] Failed to get next step: {e}")
        return None


# ====== Clarify Logic ======
def should_run_clarify(
    text: str,
    has_ambiguous: bool = False,
    profile_name: str = "default",
) -> bool:
    """
    Clarify 実行条件を一箇所に集約。
    - ambiguous なフラグが立っていればほぼ必ず Clarify
    - それ以外は clarify_threshold で確率制御
    """
    threshold = routing_config.get_clarify_threshold(profile_name)
    threshold = max(0.0, min(1.0, threshold))  # 0〜1にクリップ
    
    if has_ambiguous:
        # あいまいフラグが立ってるなら強めに Clarify
        if threshold < 0.5:
            threshold = 0.5
        return random.random() < threshold
    
    # 通常テキスト
    return random.random() < threshold


def run_clarify_at_depth(
    text: str,
    depth: int,
    retries: Optional[int] = None,
    profile_name: str = "default",
    context: Optional[Dict[str, Any]] = None,
    options: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    指定された深度でClarify処理を実行
    
    Parameters
    ----------
    text : str
        入力テキスト
    depth : int
        深度（0, 1, 3）
    retries : Optional[int]
        リトライ回数（None の場合は設定ファイルから取得）
    profile_name : str
        プロファイル名
    context : Optional[Dict[str, Any]]
        Context bundle（意味の安定炉）
    
    Returns
    -------
    Dict[str, Any]
        Clarify結果
        - needs_clarify: bool
        - clarified_text: str
        - mini_id: str
        - depth: int
    """
    if retries is None:
        retries = routing_config.get_retry_limit(profile_name)
    
    for attempt in range(retries):
        try:
            mini_info = select_clarify_mini_by_depth(depth, profile_name=profile_name)
            if not mini_info:
                if attempt < retries - 1:
                    logger.warning(f"[ClarifyDepth:{depth}] No mini available, retrying... ({attempt + 1}/{retries})")
                    time.sleep(RETRY_DELAY_SEC)
                    continue
                raise HTTPException(
                    status_code=503,
                    detail=f"No Clarify Mini with depth {depth} available"
                )
            
            mini_id = mini_info.get("mini_id")
            endpoints = mini_info.get("endpoints", {})
            clarify_url = endpoints.get("clarify")
            
            if not clarify_url:
                raise HTTPException(
                    status_code=503,
                    detail=f"Mini '{mini_id}' does not have clarify endpoint"
                )
            
            start_time = time.time()
            
            # Input Injection: contextをリクエストに含める
            # mode="clarify" を指定して、Clarify Mini に短縮版ヒントを使用させる
            request_payload = {
                "text": text,
                "mode": "clarify"  # Clarify 用の短縮版ヒントモード
            }
            if context:
                request_payload["context"] = context
            # Auto Depth Loop: optionsを渡す（depthを含む）
            if options:
                request_payload["options"] = options
            
            resp = requests.post(
                clarify_url,
                json=request_payload,
                timeout=30 if depth >= 3 else 10,  # depth3は長めのタイムアウト
                headers={"Content-Type": "application/json; charset=utf-8"}
            )
            resp.raise_for_status()
            # UTF-8 エンコーディングを明示的に指定
            resp.encoding = "utf-8"
            result = resp.json()
            
            latency_ms = (time.time() - start_time) * 1000
            
            # スコア更新
            update_mini_score(mini_id, True, latency_ms)
            
            # ハートビート送信
            send_mini_heartbeat(mini_id)
            
            # レスポンス形式を統一
            needs_clarify = result.get("clarify_needed", False)
            clarified_text = result.get("clarified_text", text)
            
            if "clarify_needed" not in result:
                # 既存の形式に対応
                needs_clarify = result.get("needs_clarify", False)
                clarified_text = result.get("clarified_text", text)
            
            # clarified_textが返されていない場合は、元のテキストを使用
            # または、questionsがある場合は質問をテキストに変換
            if not clarified_text or clarified_text == text:
                questions = result.get("questions", [])
                if questions:
                    # 質問をテキストに変換
                    clarified_text = f"{text}\n\n【確認事項】\n" + "\n".join(f"- {q}" for q in questions)
                else:
                    clarified_text = text
            
            # ReasoningLogMiniに思考トレースを記録
            log_reasoning(
                mini_name="ClarifyMini",
                task=f"clarify_depth_{depth}",
                input_data={
                    "text": text[:200],  # 長すぎる場合は切り詰め
                    "mode": request_payload.get("mode", "clarify"),
                    "has_context": context is not None,
                    "has_options": options is not None
                },
                result={
                    "needs_clarify": needs_clarify,
                    "decision": "needs_clarify" if needs_clarify else "no_clarify_needed",
                    "questions_count": len(result.get("questions", [])),
                    "tags": result.get("tags", [])
                },
                context={
                    "mini_id": mini_id,
                    "depth": depth,
                    "latency_ms": round(latency_ms, 2),
                    "clarified_length": len(clarified_text)
                }
            )
            
            return {
                "needs_clarify": needs_clarify,
                "clarified_text": clarified_text,
                "mini_id": mini_id,
                "depth": depth,
                "questions": result.get("questions", []),  # 質問リストも含める
                "tags": result.get("tags", []),  # タグも含める（構造不足判定用）
            }
        
        except requests.exceptions.RequestException as e:
            logger.error(f"[ClarifyDepth:{depth}] Request failed (attempt {attempt + 1}/{retries}): {e}")
            
            # エラー検知 → FixMiniに復旧を依頼（半自動モード）
            recovery_triggered = False
            error_code = None
            action = None
            
            if is_port_conflict_error(e):
                error_code = "PortConflict"
                action = "restart_mini_service"
                recovery_triggered = True
            elif is_connection_refused_error(e):
                error_code = "ConnectionRefused"
                action = "restart_mini_service"
                recovery_triggered = True
            
            if recovery_triggered:
                logger.warning(
                    f"[Commander] Recovery triggered: mini=ClarifyMini, "
                    f"error_code={error_code}, action={action}"
                )
                # AnalyzerMiniから推奨アクションを取得してから実行
                rec_result = _recovery_client.execute(
                    mini="ClarifyMini",
                    error_code=error_code,
                    action=action,  # 初期推測は渡すが、AnalyzerMiniが最適化する
                    context={"mini_name": "ClarifyMini"},
                    detected_by="Commander",
                    use_analyzer=True  # AnalyzerMiniを使用
                )
                if rec_result and rec_result.get("success"):
                    logger.info(
                        f"[Commander] Recovery succeeded: {rec_result.get('detail', {})}"
                    )
                    # 復旧成功時は少し待ってからリトライ
                    time.sleep(2)
                else:
                    logger.warning(
                        f"[Commander] Recovery failed or no response: {rec_result}"
                    )
            
            if attempt < retries - 1:
                time.sleep(RETRY_DELAY_SEC)
                continue
            raise HTTPException(
                status_code=502,
                detail=f"Clarify depth {depth} request failed: {e}"
            )
        except Exception as e:
            logger.error(f"[ClarifyDepth:{depth}] Error (attempt {attempt + 1}/{retries}): {e}")
            if attempt < retries - 1:
                time.sleep(RETRY_DELAY_SEC)
                continue
            raise HTTPException(
                status_code=500,
                detail=str(e)
            )
    
    raise HTTPException(
        status_code=500,
        detail=f"Clarify depth {depth} failed after all retries"
    )


def run_multi_depth_clarify(
    text: str,
    profile_name: str = "default",
    context: Optional[Dict[str, Any]] = None,
    options: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    多段Clarify処理を実行（depth0→1→3）
    
    Parameters
    ----------
    text : str
        入力テキスト
    profile_name : str
        プロファイル名
    
    Returns
    -------
    Dict[str, Any]
        多段Clarify結果
        - needs_clarify: bool
        - clarified_text: str
        - depth0_result: Dict
        - depth1_result: Optional[Dict]
        - depth3_result: Optional[Dict]
        - ambiguity_score: float
    """
    depth0_result = None
    depth1_result = None
    depth3_result = None
    final_text = text
    ambiguity_score = 0.0
    
    try:
        # Depth0: 必ず実行
        logger.info("[MultiDepthClarify] Running depth 0...")
        depth0_result = run_clarify_at_depth(text, depth=0, profile_name=profile_name, context=context, options=options)
        final_text = depth0_result.get("clarified_text", text)
        needs_clarify_depth0 = depth0_result.get("needs_clarify", False)
        
        if not needs_clarify_depth0:
            # depth0で解決した場合は終了
            return {
                "needs_clarify": False,
                "clarified_text": final_text,
                "depth0_result": depth0_result,
                "depth1_result": None,
                "depth3_result": None,
                "ambiguity_score": 0.0,
            }
        
        # Ambiguity計算
        ambiguity_score = calculate_ambiguity(depth0_result, text)
        logger.info(f"[MultiDepthClarify] Ambiguity score: {ambiguity_score:.3f}")
        
        # Depth1: ambiguity >= 0.3 の場合に実行
        if ambiguity_score >= 0.3:
            logger.info("[MultiDepthClarify] Running depth 1...")
            try:
                depth1_result = run_clarify_at_depth(final_text, depth=1, profile_name=profile_name, context=context, options=options)
                final_text = depth1_result.get("clarified_text", final_text)
                
                # Depth1の結果から構造不足を判定
                # 「構造」「全体」「階層」「依存」などのキーワードが含まれる場合
                structural_keywords = [
                    "構造", "全体", "階層", "依存", "関係", "整合性",
                    "構造化", "多視点", "衝突", "整合", "一貫性",
                    "アーキテクチャ", "設計", "構成", "レイアウト"
                ]
                needs_structure = any(kw in final_text for kw in structural_keywords)
                
                # Depth1の結果に「構造不足」タグがある場合も判定
                depth1_tags = depth1_result.get("tags", [])
                if isinstance(depth1_tags, list):
                    needs_structure = needs_structure or any("構造" in str(tag) for tag in depth1_tags)
                
                # Depth3: ambiguity >= 0.6 または構造不足が判定された場合に実行
                if ambiguity_score >= 0.6 or needs_structure:
                    logger.info("[MultiDepthClarify] Running depth 3...")
                    try:
                        depth3_result = run_clarify_at_depth(final_text, depth=3, profile_name=profile_name, context=context, options=options)
                        final_text = depth3_result.get("clarified_text", final_text)
                    except Exception as e:
                        logger.warning(f"[MultiDepthClarify] Depth3 failed: {e}, using depth1 result")
            except Exception as e:
                logger.warning(f"[MultiDepthClarify] Depth1 failed: {e}, using depth0 result")
        
        return {
            "needs_clarify": True,
            "clarified_text": final_text,
            "depth0_result": depth0_result,
            "depth1_result": depth1_result,
            "depth3_result": depth3_result,
            "ambiguity_score": ambiguity_score,
        }
    
    except Exception as e:
        logger.error(f"[MultiDepthClarify] Error: {e}")
        # エラー時はdepth0の結果を返す
        if depth0_result:
            return {
                "needs_clarify": depth0_result.get("needs_clarify", False),
                "clarified_text": depth0_result.get("clarified_text", text),
                "depth0_result": depth0_result,
                "depth1_result": depth1_result,
                "depth3_result": depth3_result,
                "ambiguity_score": ambiguity_score,
            }
        raise


def run_clarify(text: str, retries: Optional[int] = None, profile_name: str = "default", context: Optional[Dict[str, Any]] = None, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Clarify処理を実行（多段Clarifyを使用）
    
    Parameters
    ----------
    text : str
        入力テキスト
    retries : Optional[int]
        リトライ回数（互換性のため残すが、多段Clarifyでは使用しない）
    profile_name : str
        プロファイル名
    context : Optional[Dict[str, Any]]
        Context bundle（意味の安定炉）
    
    Returns
    -------
    Dict[str, Any]
        Clarify結果（後方互換性のため、既存形式も返す）
        - needs_clarify: bool
        - clarified_text: str
        - mini_id: str (depth0のmini_id)
    """
    multi_result = run_multi_depth_clarify(text, profile_name=profile_name, context=context, options=options)
    
    # 既存形式との互換性を保つ
    depth0_result = multi_result.get("depth0_result", {})
    
    return {
        "needs_clarify": multi_result.get("needs_clarify", False),
        "clarified_text": multi_result.get("clarified_text", text),
        "mini_id": depth0_result.get("mini_id"),  # Metrics用
        # 拡張情報
        "multi_depth_result": multi_result,
    }


def run_clarify_projections(
    text: str,
    context: Optional[Dict[str, Any]],
    commit_result: Dict[str, Any],
    max_projections: int = 2,
    profile_name: str = "default",
) -> List[Tuple[str, str]]:
    """
    Multi-Clarify Projection を実行
    
    Commit完了後に、複数のClarify Miniに「このタスクは何をしたいか」「制約は何か」を
    確認質問として投げ、意味の投影（Projection）を取得する。
    
    Parameters
    ----------
    text : str
        オリジナル入力テキスト
    context : Optional[Dict[str, Any]]
        Context bundle（意味の安定炉）
    commit_result : Dict[str, Any]
        Commit結果
    max_projections : int
        最大投影数（デフォルト: 2）
    profile_name : str
        プロファイル名
    
    Returns
    -------
    List[Tuple[str, str]]
        (mini_id, projection_text) のリスト
    """
    projections: List[Tuple[str, str]] = []
    
    if not DRIFT_REGULARIZER_AVAILABLE:
        logger.warning("[ClarifyProjection] drift_regularizer not available, skipping projections")
        return projections
    
    try:
        # Depth0のClarify Miniからランダム/weight付きで max_projections 個選ぶ
        status_data = get_minis_status()
        if status_data.get("status") != "ok":
            logger.warning("[ClarifyProjection] Failed to get minis status")
            return projections
        
        minis = status_data.get("minis", [])
        depth0_clarify_minis = [
            m for m in minis
            if m.get("status") == "idle"
            and m.get("role") == "clarify"
            and m.get("depth") == 0
        ]
        
        if not depth0_clarify_minis:
            logger.warning("[ClarifyProjection] No depth0 clarify minis available")
            return projections
        
        # Weightを考慮してソート
        def score_with_weight(m: Dict[str, Any]) -> float:
            base = float(m.get("score", 0.0) or 0.0)
            mini_id = str(m.get("mini_id", ""))
            weight = routing_config.get_mini_weight(
                mini_id=mini_id,
                profile=profile_name,
                default=1.0,
                role="clarify",
                depth=0,
            )
            if weight <= 0:
                weight = 0.1
            return base * weight
        
        depth0_clarify_minis_sorted = sorted(depth0_clarify_minis, key=score_with_weight, reverse=True)
        
        # 上位 max_projections 個を選択
        selected_minis = depth0_clarify_minis_sorted[:max_projections]
        
        # 各Miniにprojectionリクエストを送る
        for mini_info in selected_minis:
            mini_id = mini_info.get("mini_id")
            endpoints = mini_info.get("endpoints", {})
            clarify_url = endpoints.get("clarify")
            
            if not clarify_url:
                logger.warning(f"[ClarifyProjection] Mini '{mini_id}' does not have clarify endpoint")
                continue
            
            try:
                # projection モードでリクエスト
                request_payload = {
                    "text": text,
                    "mode": "projection",
                    "context": context,
                }
                
                resp = requests.post(
                    clarify_url,
                    json=request_payload,
                    timeout=10,
                    headers={"Content-Type": "application/json; charset=utf-8"}
                )
                resp.raise_for_status()
                # UTF-8 エンコーディングを明示的に指定
                resp.encoding = "utf-8"
                result = resp.json()
                
                # projection_textを取得
                projection_text = result.get("projection_text", "")
                if not projection_text:
                    # フォールバック: clarified_text から取得
                    projection_text = result.get("clarified_text", "")
                
                if projection_text:
                    projections.append((mini_id, projection_text))
                    logger.info(f"[ClarifyProjection] Got projection from {mini_id}: {projection_text[:50]}...")
                else:
                    logger.warning(f"[ClarifyProjection] Empty projection from {mini_id}")
            
            except Exception as e:
                logger.warning(f"[ClarifyProjection] Failed to get projection from {mini_id}: {e}")
                continue
        
        logger.info(f"[ClarifyProjection] Collected {len(projections)} projections")
        return projections
    
    except Exception as e:
        logger.error(f"[ClarifyProjection] Error: {e}", exc_info=True)
        return projections


# ====== Commit Logic ======
def run_commit(text: str, operation: str = "summarize", retries: Optional[int] = None, profile_name: str = "default", context: Optional[Dict[str, Any]] = None, options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Commit処理を実行
    
    Parameters
    ----------
    text : str
        入力テキスト
    operation : str
        操作名
    retries : Optional[int]
        リトライ回数（None の場合は設定ファイルから取得）
    profile_name : str
        プロファイル名
    context : Optional[Dict[str, Any]]
        Context bundle（意味の安定炉）
    
    Returns
    -------
    Dict[str, Any]
        Commit結果
        - status: str
        - operation: str
        - result: str
    """
    if retries is None:
        retries = routing_config.get_retry_limit(profile_name)
    
    for attempt in range(retries):
        try:
            mini_info = select_commit_mini(profile_name=profile_name)
            if not mini_info:
                if attempt < retries - 1:
                    logger.warning(f"[Commit] No mini available, retrying... ({attempt + 1}/{retries})")
                    time.sleep(RETRY_DELAY_SEC)
                    continue
                raise HTTPException(
                    status_code=503,
                    detail="No Commit Mini available"
                )
            
            mini_id = mini_info.get("mini_id")
            endpoints = mini_info.get("endpoints", {})
            commit_url = endpoints.get("commit")
            
            if not commit_url:
                raise HTTPException(
                    status_code=503,
                    detail=f"Mini '{mini_id}' does not have commit endpoint"
                )
            
            start_time = time.time()
            
            # Input Injection: contextをリクエストに含める
            request_payload = {"text": text, "operation": operation}
            if context:
                request_payload["context"] = context
            # Auto Depth Loop: optionsを渡す（depthを含む）
            if options:
                request_payload["options"] = options
            
            resp = requests.post(
                commit_url,
                json=request_payload,
                timeout=30,
                headers={"Content-Type": "application/json; charset=utf-8"}
            )
            resp.raise_for_status()
            # UTF-8 エンコーディングを明示的に指定
            resp.encoding = "utf-8"
            result = resp.json()
            
            latency_ms = (time.time() - start_time) * 1000
            
            # スコア更新
            update_mini_score(mini_id, True, latency_ms)
            
            # ハートビート送信
            send_mini_heartbeat(mini_id)
            
            # レスポンス形式を統一
            commit_result = {
                "status": result.get("status", "ok"),
                "operation": operation,
                "result": result.get("result", result.get("output", "")),
                "mini_id": mini_id,  # Metrics 用に追加
            }
            
            # ReasoningLogMiniに思考トレースを記録
            log_reasoning(
                mini_name="CommitMini",
                task="commit_task",
                input_data={
                    "text": text[:200],  # 長すぎる場合は切り詰め
                    "operation": operation,
                    "has_context": context is not None,
                    "has_options": options is not None
                },
                result={
                    "status": commit_result["status"],
                    "decision": f"commit_{operation}",
                    "result": commit_result["result"][:200] if isinstance(commit_result["result"], str) else commit_result["result"]
                },
                context={
                    "mini_id": mini_id,
                    "latency_ms": round(latency_ms, 2),
                    "operation": operation,
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "message": result.get("message", "")[:100] if isinstance(result.get("message"), str) else ""
                }
            )
            
            return commit_result
        
        except requests.exceptions.RequestException as e:
            logger.error(f"[Commit] Request failed (attempt {attempt + 1}/{retries}): {e}")
            if attempt < retries - 1:
                time.sleep(RETRY_DELAY_SEC)
                continue
            raise HTTPException(
                status_code=502,
                detail=f"Commit request failed: {e}"
            )
        except Exception as e:
            logger.error(f"[Commit] Error (attempt {attempt + 1}/{retries}): {e}")
            if attempt < retries - 1:
                time.sleep(RETRY_DELAY_SEC)
                continue
            raise HTTPException(
                status_code=500,
                detail=str(e)
            )
    
    raise HTTPException(
        status_code=500,
        detail="Commit failed after all retries"
    )


# ====== PDCA Logger ======
def log_pdca_metrics(metrics: Dict[str, Any]):
    """
    PDCAメトリクスをログに記録
    
    Parameters
    ----------
    metrics : Dict[str, Any]
        メトリクスデータ
    """
    try:
        metrics["timestamp"] = datetime.now().isoformat()
        
        with open(PDCA_LOG_FILE, "a", encoding="utf-8") as f:
            json.dump(metrics, f, ensure_ascii=False)
            f.write("\n")
        
        logger.debug(f"[PDCA] Metrics logged: {metrics.get('operation', 'unknown')}")
    except Exception as e:
        logger.error(f"Failed to log PDCA metrics: {e}")


# ====== Pipeline Metrics Logger ======
def log_pipeline_metrics(
    operation: str,
    clarify_info: Dict[str, Any],
    commit_info: Dict[str, Any],
    latency_ms: float,
    clarify_needed_initial: bool = False,
    file_path: Optional[Path] = None,
    drift_report: Optional[Any] = None,
) -> None:
    """
    Pipeline Metrics をログに記録（NoStall Pipeline Metric v1 正式版）
    
    Parameters
    ----------
    operation : str
        実行された操作
    clarify_info : Dict[str, Any]
        Clarify処理の情報
        - needs_initial: bool (初期判定でclarifyが必要だったか)
        - loops: int (clarify処理の実行回数)
        - mini_id: Optional[str] (使用されたclarify miniのID)
    commit_info : Dict[str, Any]
        Commit処理の情報
        - attempts: int (commit処理の試行回数)
        - mini_id: Optional[str] (使用されたcommit miniのID)
        - success: bool (成功/失敗)
        - error_type: Optional[str] (エラーの種類)
    latency_ms : float
        パイプライン全体のレイテンシ（ミリ秒）
    clarify_needed_initial : bool
        初期判定でclarifyが必要だったか
    file_path : Optional[Path]
        ログファイルのパス（None の場合はデフォルト）
    drift_report : Optional[Any]
        DriftReport（Multi-Clarify Projectionの結果）
    """
    if file_path is None:
        file_path = PIPELINE_METRICS_FILE
    
    try:
        # ディレクトリが存在しない場合は作成
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Mini情報からroleを取得
        clarify_mini_id = clarify_info.get("mini_id")
        commit_mini_id = commit_info.get("mini_id")
        role_info = commit_info.get("role_info")  # role_resultから取得
        
        # roleを決定（優先順位: role_info > mini_idから推測）
        clarify_role = None
        commit_role = None
        role_role = None
        
        # 多段Clarifyの結果からdepth情報を取得
        multi_depth_result = clarify_info.get("multi_depth_result")
        clarify_depth = None
        depth1_mini_id = None
        depth3_mini_id = None
        
        if clarify_mini_id:
            # Mini情報からroleとdepthを取得
            try:
                status_data = get_minis_status()
                minis = status_data.get("minis", [])
                for m in minis:
                    if m.get("mini_id") == clarify_mini_id:
                        clarify_role = m.get("role") or "clarify"
                        clarify_depth = m.get("depth", 0)
                        break
            except Exception:
                clarify_role = "clarify"  # フォールバック
                clarify_depth = 0
        
        # 多段Clarifyの結果からdepth1/depth3のmini_idを取得
        if multi_depth_result:
            depth1_result = multi_depth_result.get("depth1_result")
            depth3_result = multi_depth_result.get("depth3_result")
            if depth1_result:
                depth1_mini_id = depth1_result.get("mini_id")
            if depth3_result:
                depth3_mini_id = depth3_result.get("mini_id")
        
        if commit_mini_id:
            try:
                status_data = get_minis_status()
                minis = status_data.get("minis", [])
                for m in minis:
                    if m.get("mini_id") == commit_mini_id:
                        commit_role = m.get("role") or "commit"
                        break
            except Exception:
                commit_role = "commit"  # フォールバック
        
        if role_info:
            role_role = role_info.get("role")
        
        # Drift情報を取得
        drift_score_value = None
        drift_flag = False
        drift_projection_count = 0
        
        if drift_report:
            drift_score_value = drift_report.drift_score
            drift_flag = drift_score_value >= 0.4  # 0.4以上でTrue
            drift_projection_count = len(drift_report.projections)
        
        metrics = {
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "request_id": str(uuid.uuid4()),
            "operation": operation,
            # clarify phase
            "clarify_needed_initial": clarify_needed_initial,
            "clarify_loops": clarify_info.get("loops", 0),
            "clarify_mini_id": clarify_mini_id,
            "clarify_role": clarify_role or "clarify",
            "clarify_depth": clarify_depth,
            # depth1 phase
            "clarify_depth1_mini_id": depth1_mini_id,
            # depth3 phase
            "clarify_depth3_mini_id": depth3_mini_id,
            # commit phase
            "commit_attempts": commit_info.get("attempts", 0),
            "commit_mini_id": commit_mini_id,
            "commit_role": commit_role or "commit",
            # role phase (reviewer/optimizer)
            "role_mini_id": role_info.get("mini_id") if role_info else None,
            "role_role": role_role,
            # result / success
            "success": commit_info.get("success", False),
            "error_type": commit_info.get("error_type"),
            # performance
            "latency_ms": round(latency_ms, 2),
            # drift regularization (Multi-Clarify Projection)
            "drift_score": round(drift_score_value, 4) if drift_score_value is not None else None,
            "drift_flag": drift_flag,
            "drift_projection_count": drift_projection_count,
        }
        
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(metrics, ensure_ascii=False) + "\n")
        
        logger.debug(f"[PipelineMetrics] Logged: operation={operation}, success={metrics['success']}")
    except Exception as e:
        logger.error(f"Failed to log pipeline metrics: {e}")


# ====== Clarify → Commit Pipeline ======
def select_mini_by_role(role: str, profile_name: str = "default") -> Optional[Dict[str, Any]]:
    """
    Role別のMiniを選択（Reviewer, Optimizerなど）
    
    Parameters
    ----------
    role : str
        ロール名（"reviewer", "optimizer"など）
    profile_name : str
        プロファイル名
    
    Returns
    -------
    Optional[Dict[str, Any]]
        選択されたMini情報、見つからない場合はNone
    """
    try:
        status_data = get_minis_status()
        if status_data.get("status") != "ok":
            logger.warning(f"[SelectRole:{role}] Status not ok: {status_data}")
            return None
        
        minis = status_data.get("minis", [])
        
        # Roleでフィルタリング
        role_minis = [
            m for m in minis
            if m.get("status") == "idle" and m.get("role") == role
        ]
        
        if not role_minis:
            logger.warning(f"[SelectRole:{role}] No {role} mini found")
            return None

        # --- Structure OS selection (strategy-aware) ---
        if STRUCTURE_SELECTION_AVAILABLE and select_best_status_mini_id is not None:
            try:
                strategy_mode = os.environ.get("NOSTALL_STRUCTURE_MODE", "structure_opt").strip() or "structure_opt"
                if MODE_ROUTER_AVAILABLE and select_structure_strategy_mode is not None:
                    router = select_structure_strategy_mode(
                        default_mode=strategy_mode,
                        metrics_log_dir=Path("nostall_os/parallel_logs"),
                    )
                    strategy_mode = str(router.get("selected_mode") or strategy_mode)
                selected_id = select_best_status_mini_id(
                    minis=role_minis,
                    role=role,
                    strategy_mode=strategy_mode,
                    intent=f"role:{role}",
                )
                if selected_id:
                    for mini in role_minis:
                        if str(mini.get("mini_id")) == selected_id:
                            logger.info(
                                f"[SelectRole:{role}] Selected by StructureOS: {selected_id} "
                                f"(strategy_mode={strategy_mode})"
                            )
                            return mini
            except Exception as e:
                logger.warning(f"[SelectRole:{role}] StructureOS selection failed: {e}")

        # --- MetaFluxRouter 経由で Aggregator の推薦を反映（あれば最優先で採用） ---
        chosen_by_router: Optional[str] = None
        if META_FLUX_ROUTER is not None:
            try:
                all_ids = [
                    str(m.get("mini_id"))
                    for m in role_minis
                    if m.get("mini_id")
                ]
                if all_ids:
                    chosen_by_router = META_FLUX_ROUTER.choose_next_mini(
                        all_minis=all_ids,
                        current_task=role,
                        context={"profile": profile_name},
                    )
                    if chosen_by_router and chosen_by_router in all_ids:
                        for m in role_minis:
                            if str(m.get("mini_id")) == chosen_by_router:
                                logger.info(
                                    f"[SelectRole:{role}] Selected by MetaFluxRouter: "
                                    f"{chosen_by_router}"
                                )
                                return m
            except Exception as e:
                logger.warning(f"[SelectRole:{role}] MetaFluxRouter failed: {e}")
        
        # --- 既存の Weight ロジックでフォールバック選択 ---
        def score_with_weight(m: Dict[str, Any]) -> float:
            base = float(m.get("score", 0.0) or 0.0)
            mini_id = str(m.get("mini_id", ""))
            role_name = m.get("role", role)  # 関数の引数roleを使用
            weight = routing_config.get_mini_weight(
                mini_id=mini_id,
                profile=profile_name,
                default=1.0,
                role=role_name,
            )
            if weight <= 0:
                weight = 0.1
            return base * weight
        
        role_minis_sorted = sorted(role_minis, key=score_with_weight, reverse=True)
        top_score = score_with_weight(role_minis_sorted[0])
        top_group = [m for m in role_minis_sorted if score_with_weight(m) == top_score]
        selected = random.choice(top_group)
        
        logger.info(
            f"[SelectRole:{role}] Selected (fallback): "
            f"{selected.get('mini_id')}, score={score_with_weight(selected):.3f}"
        )
        return selected
    
    except Exception as e:
        logger.error(f"[SelectRole:{role}] Failed to select {role} mini: {e}", exc_info=True)
        return None


def run_role(text: str, role: str, operation: str = "summarize", profile_name: str = "default", context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Role別のMiniを実行（Reviewer, Optimizerなど）
    
    Parameters
    ----------
    text : str
        入力テキスト
    role : str
        ロール名（"reviewer", "optimizer"など）
    operation : str
        操作名
    profile_name : str
        プロファイル名
    context : Optional[Dict[str, Any]]
        Context bundle（意味の安定炉）
    
    Returns
    -------
    Dict[str, Any]
        Role実行結果
    """
    retries = routing_config.get_retry_limit(profile_name)
    
    for attempt in range(retries):
        try:
            # Role別のMiniを選択
            mini_info = select_mini_by_role(role, profile_name=profile_name)
            if not mini_info:
                if attempt < retries - 1:
                    logger.warning(f"[Role:{role}] No mini available, retrying... ({attempt + 1}/{retries})")
                    time.sleep(RETRY_DELAY_SEC)
                    continue
                raise HTTPException(
                    status_code=503,
                    detail=f"No {role} mini available"
                )
            
            mini_id = mini_info["mini_id"]
            endpoints = mini_info.get("endpoints", {})
            
            # Role別のエンドポイントを決定
            role_endpoint_map = {
                "reviewer": "review",
                "optimizer": "optimize"
            }
            endpoint_name = role_endpoint_map.get(role, role)
            role_url = endpoints.get(endpoint_name)
            
            if not role_url:
                raise HTTPException(
                    status_code=503,
                    detail=f"Mini '{mini_id}' does not have {endpoint_name} endpoint"
                )
            
            start_time = time.time()
            
            # Input Injection: contextをリクエストに含める
            request_payload = {"text": text, "operation": operation}
            if context:
                request_payload["context"] = context
            
            resp = requests.post(
                role_url,
                json=request_payload,
                timeout=30,
                headers={"Content-Type": "application/json; charset=utf-8"}
            )
            resp.raise_for_status()
            # UTF-8 エンコーディングを明示的に指定
            resp.encoding = "utf-8"
            result = resp.json()
            
            latency_ms = (time.time() - start_time) * 1000
            
            # スコア更新
            update_mini_score(mini_id, True, latency_ms)
            
            # ハートビート送信
            send_mini_heartbeat(mini_id)
            
            # Aggregator Mini に通知
            output_result = result.get("result", result.get("text", ""))
            notify_aggregator(
                mini_name=mini_id,
                output=output_result,
                metadata={
                    "success": True,
                    "latency_ms": latency_ms,
                    "role": role,
                    "operation": operation,
                }
            )
            
            # Aggregator Mini にスコアを記録
            log_mini_score(
                mini_name=mini_id,
                success=True,
                score=1.0,
                metadata={
                    "latency_ms": latency_ms,
                    "role": role,
                }
            )
            
            return {
                "status": "ok",
                "result": output_result,
                "mini_id": mini_id,
                "role": role,
                "latency_ms": latency_ms
            }
        
        except requests.exceptions.RequestException as e:
            logger.error(f"[Role:{role}] Request failed (attempt {attempt + 1}/{retries}): {e}")
            # エラー時にもAggregatorに通知（mini_idが取得できている場合のみ）
            if attempt == retries - 1:  # 最後のリトライ時
                try:
                    mini_info = select_mini_by_role(role, profile_name=profile_name)
                    if mini_info:
                        mini_id = mini_info.get("mini_id")
                        log_mini_score(
                            mini_name=mini_id,
                            success=False,
                            score=0.0,
                            metadata={
                                "error": str(e),
                                "role": role,
                            }
                        )
                except Exception:
                    pass  # Aggregator通知失敗は無視
            
            if attempt < retries - 1:
                time.sleep(RETRY_DELAY_SEC)
                continue
            raise HTTPException(
                status_code=502,
                detail=f"{role} request failed: {e}"
            )
        except Exception as e:
            logger.error(f"[Role:{role}] Error (attempt {attempt + 1}/{retries}): {e}")
            # エラー時にもAggregatorに通知（mini_idが取得できている場合のみ）
            if attempt == retries - 1:  # 最後のリトライ時
                try:
                    mini_info = select_mini_by_role(role, profile_name=profile_name)
                    if mini_info:
                        mini_id = mini_info.get("mini_id")
                        log_mini_score(
                            mini_name=mini_id,
                            success=False,
                            score=0.0,
                            metadata={
                                "error": str(e),
                                "role": role,
                            }
                        )
                except Exception:
                    pass  # Aggregator通知失敗は無視
            
            if attempt < retries - 1:
                time.sleep(RETRY_DELAY_SEC)
                continue
            raise HTTPException(
                status_code=500,
                detail=str(e)
            )
    
    raise HTTPException(
        status_code=500,
        detail=f"{role} failed after all retries"
    )


def run_clarify_commit_pipeline(text: str, operation: str = "summarize", options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Clarify → Commit パイプラインを実行
    
    Parameters
    ----------
    text : str
        入力テキスト
    operation : str
        操作名
    options : Optional[Dict[str, Any]]
        オプション（depth など）
    
    Returns
    -------
    Dict[str, Any]
        パイプライン実行結果
    """
    pipeline_start_time = time.time()
    clarify_result = None
    commit_result = None
    error_message = None
    
    # Metrics 追跡用
    clarify_info = {
        "needs_initial": False,
        "loops": 0,
        "mini_id": None,
    }
    commit_info = {
        "attempts": 0,
        "mini_id": None,
        "success": False,
        "error_type": None,
    }
    
    profile_name = get_active_profile_name()
    
    # Input Injection: パイプライン開始時に「意味の核」を作る
    context_bundle = None
    context_dict = None
    if CONTEXT_INJECTOR_AVAILABLE:
        try:
            context_bundle = build_context_bundle(text, operation)
            context_dict = context_bundle.to_dict()
            logger.info(f"[Pipeline] Context bundle created: intent={context_bundle.intent}, key_phrases={len(context_bundle.key_phrases)}")
        except Exception as e:
            logger.warning(f"[Pipeline] Failed to create context bundle: {e}")
    
    try:
        # Clarify を実行するかどうかを判定
        # 簡易的な判定: テキストが短い、または曖昧な表現がある場合
        has_ambiguous = len(text) < 20 or any(word in text for word in ["もっと", "いい感じ", "それ", "あれ", "全部", "すべて"])
        clarify_needed_initial = has_ambiguous
        need_clarify = should_run_clarify(
            text=text,
            has_ambiguous=has_ambiguous,
            profile_name=profile_name,
        )
        
        clarify_info["needs_initial"] = clarify_needed_initial
        
        if need_clarify:
            # Clarify処理（多段Clarify）
            # Input Injection: context_bundleを渡す
            logger.info(f"[Pipeline] Starting multi-depth clarify for operation: {operation}")
            clarify_result = run_clarify(text, profile_name=profile_name, context=context_dict, options=options)
            
            needs_clarify = clarify_result.get("needs_clarify", False)
            clarified_text = clarify_result.get("clarified_text", text)
            multi_depth_result = clarify_result.get("multi_depth_result", {})
            
            # Metrics 更新
            clarify_info["loops"] = 1
            clarify_info["mini_id"] = clarify_result.get("mini_id")
            clarify_info["multi_depth_result"] = multi_depth_result  # 多段Clarify結果を保存
            
            # 多段Clarifyの結果をログ
            if multi_depth_result:
                ambiguity_score = multi_depth_result.get("ambiguity_score", 0.0)
                depth1_result = multi_depth_result.get("depth1_result")
                depth3_result = multi_depth_result.get("depth3_result")
                logger.info(f"[Pipeline] Multi-depth clarify completed: ambiguity={ambiguity_score:.3f}, depth1={depth1_result is not None}, depth3={depth3_result is not None}")
            
            logger.info(f"[Pipeline] Clarify completed: needs_clarify={needs_clarify}")
            
            # 未来読みOSで処理（Clarify結果）
            if future_commander and clarify_result:
                try:
                    future_result = future_commander.process_mini_output(
                        mini_name="clarify_mini",
                        mini_output=clarify_result,
                        mini_divergence=None
                    )
                    future_commander.record_result(future_result)
                    
                    # 未来予兆が検知された場合
                    if future_result.get("forewarned", False):
                        logger.warning(
                            f"[Commander] Future forewarning detected (Clarify): "
                            f"Score={future_result['future_score']['score']:.3f} "
                            f"({future_result['future_score']['interpretation']})"
                        )
                except Exception as e:
                    logger.warning(f"[Commander] Future reading processing failed for clarify: {e}")
            
            # needs_clarifyがFalseの場合は、clarified_textをそのまま使用
            final_text = clarified_text
        else:
            # Clarify をスキップ
            logger.info(f"[Pipeline] Skipping clarify (threshold not met)")
            clarify_result = {
                "needs_clarify": False,
                "clarified_text": text,
                "multi_depth_result": None
            }
            clarify_info["multi_depth_result"] = None
            final_text = text
        
        # Commit処理
        # Input Injection: context_bundleを渡す
        logger.info(f"[Pipeline] Starting commit for operation: {operation}")
        commit_result = run_commit(final_text, operation, profile_name=profile_name, context=context_dict, options=options)
        
        # Metrics 更新
        commit_info["attempts"] = 1
        commit_info["success"] = commit_result.get("status") == "ok"
        commit_info["mini_id"] = commit_result.get("mini_id")
        
        logger.info(f"[Pipeline] Commit completed: status={commit_result.get('status')}")
        
        # 未来読みOSで処理（Commit結果）
        if future_commander and commit_result:
            try:
                future_result = future_commander.process_mini_output(
                    mini_name="commit_mini",
                    mini_output=commit_result,
                    mini_divergence=None
                )
                future_commander.record_result(future_result)
                
                # 未来予兆が検知された場合
                if future_result.get("forewarned", False):
                    logger.warning(
                        f"[Commander] Future forewarning detected (Commit): "
                        f"Score={future_result['future_score']['score']:.3f} "
                        f"({future_result['future_score']['interpretation']})"
                    )
            except Exception as e:
                logger.warning(f"[Commander] Future reading processing failed for commit: {e}")
        
        # Role処理（operationに応じて）
        role_result = None
        final_result_text = commit_result.get("result", "")
        
        # summarize → Optimizer
        if operation == "summarize":
            try:
                logger.info(f"[Pipeline] Starting optimizer for operation: {operation}")
                role_result = run_role(final_result_text, "optimizer", operation, profile_name=profile_name, context=context_dict)
                if role_result and role_result.get("status") == "ok":
                    final_result_text = role_result.get("result", final_result_text)
                    logger.info(f"[Pipeline] Optimizer completed")
            except Exception as e:
                logger.warning(f"[Pipeline] Optimizer failed: {e}, using commit result")
        
        # code系 → Reviewer
        elif operation in ["code_generate", "code_review", "code_fix"]:
            try:
                logger.info(f"[Pipeline] Starting reviewer for operation: {operation}")
                role_result = run_role(final_result_text, "reviewer", operation, profile_name=profile_name, context=context_dict)
                if role_result and role_result.get("status") == "ok":
                    # Reviewerの結果は改善提案なので、元の結果とマージ
                    review_text = role_result.get("result", "")
                    final_result_text = f"{final_result_text}\n\n--- Review ---\n{review_text}"
                    logger.info(f"[Pipeline] Reviewer completed")
            except Exception as e:
                logger.warning(f"[Pipeline] Reviewer failed: {e}, using commit result")
        
        # パイプライン全体のレイテンシ計算
        pipeline_latency_ms = (time.time() - pipeline_start_time) * 1000
        
        # Multi-Clarify Projection: Commit完了後に意味の投影を取得
        drift_report = None
        if DRIFT_REGULARIZER_AVAILABLE and context_bundle:
            try:
                logger.info("[Pipeline] Running Multi-Clarify Projection...")
                projections = run_clarify_projections(
                    text=text,
                    context=context_dict,
                    commit_result=commit_result,
                    max_projections=2,
                    profile_name=profile_name,
                )
                
                if projections:
                    drift_report = compute_projection_drift(context_bundle, projections)
                    logger.info(f"[Pipeline] Drift score: {drift_report.drift_score:.3f}, projections: {len(drift_report.projections)}")
                else:
                    logger.warning("[Pipeline] No projections collected")
            except Exception as e:
                logger.warning(f"[Pipeline] Failed to compute projection drift: {e}")
        
        # Input Injection: drift_scoreを計算してメトリクスに追加（既存の実装）
        context_drift_score = None
        if CONTEXT_INJECTOR_AVAILABLE and context_bundle:
            try:
                context_drift_score = drift_score(context_bundle, final_result_text)
                logger.info(f"[Pipeline] Context drift score: {context_drift_score:.3f}")
            except Exception as e:
                logger.warning(f"[Pipeline] Failed to calculate drift score: {e}")
        
        # PDCAメトリクス記録（既存）
        pdca_metrics = {
            "operation": operation,
            "needs_clarify": clarify_info["needs_initial"],
            "clarify_success": True,
            "commit_success": commit_info["success"],
            "pipeline_latency_ms": pipeline_latency_ms,
            "input_length": len(text),
            "output_length": len(final_result_text)
        }
        if context_drift_score is not None:
            pdca_metrics["context_drift_score"] = context_drift_score
        log_pdca_metrics(pdca_metrics)
        
        # Pipeline Metrics 記録（新規）
        log_pipeline_metrics(
            operation=operation,
            clarify_info=clarify_info,
            commit_info=commit_info,
            latency_ms=pipeline_latency_ms,
            clarify_needed_initial=clarify_needed_initial,
            drift_report=drift_report,
        )
        
        result = {
            "status": "ok",
            "operation": operation,
            "result": final_result_text,
            "clarify": clarify_result,
            "commit": commit_result,
            "role": role_result,
            "pipeline_latency_ms": pipeline_latency_ms
        }
        if context_drift_score is not None:
            result["context_drift_score"] = context_drift_score
        if drift_report is not None:
            result["drift_report"] = {
                "drift_score": drift_report.drift_score,
                "projection_count": len(drift_report.projections),
            }
        return result
    
    except HTTPException as e:
        # HTTPException の場合はエラー情報を記録
        error_message = e.detail
        commit_info["success"] = False
        commit_info["error_type"] = "http_exception"
        
        pipeline_latency_ms = (time.time() - pipeline_start_time) * 1000
        log_pipeline_metrics(
            operation=operation,
            clarify_info=clarify_info,
            commit_info=commit_info,
            latency_ms=pipeline_latency_ms,
            clarify_needed_initial=clarify_needed_initial,
            drift_report=None,  # エラー時はdrift_reportなし
        )
        raise
    except Exception as e:
        error_message = str(e)
        logger.error(f"[Pipeline] Pipeline failed: {e}")
        
        commit_info["success"] = False
        commit_info["error_type"] = type(e).__name__
        
        pipeline_latency_ms = (time.time() - pipeline_start_time) * 1000
        
        # PDCAメトリクス記録（既存）
        log_pdca_metrics({
            "operation": operation,
            "clarify_success": clarify_result is not None,
            "commit_success": commit_result is not None,
            "pipeline_latency_ms": pipeline_latency_ms,
            "error": error_message
        })
        
        # Pipeline Metrics 記録（新規）
        log_pipeline_metrics(
            operation=operation,
            clarify_info=clarify_info,
            commit_info=commit_info,
            latency_ms=pipeline_latency_ms,
            clarify_needed_initial=clarify_needed_initial,
            drift_report=None,  # エラー時はdrift_reportなし
        )
        
        raise HTTPException(
            status_code=500,
            detail=f"Pipeline failed: {error_message}"
        )


# ====== FastAPI Endpoints ======
# ====== Zero-Token Communication Endpoints ======
@app.post("/zero_token/route")
async def zero_token_route(
    request: ZeroTokenRequest,
    use_integration: bool = False,
    integration_strategy: str = "weighted_majority",
    multi_candidates: int = 0
) -> Dict[str, Any]:
    """
    ゼロトークン通信ルーティングエンドポイント（複数Mini協力推論対応）
    
    Commander が記号ベースで Mini 間をルーティングする
    
    Parameters
    ----------
    use_integration : bool
        複数Miniの協力推論を使用するか（デフォルト: False）
    integration_strategy : str
        統合戦略 ("weighted_majority", "consensus", "best_confidence", "weighted_average")
    multi_candidates : int
        使用する候補数（0の場合は単一選択、1以上の場合はその数だけ並列実行）
    """
    if not ZERO_TOKEN_AVAILABLE or not _zero_token_router:
        raise HTTPException(
            status_code=503,
            detail="Zero-Token Router not available"
        )
    
    try:
        mini_names = None
        mini_candidates_info = []
        
        # 複数候補を使用する場合
        if use_integration and multi_candidates > 1:
            # opからroleを推測
            role_map = {
                "clarify": "clarification_specialist",
                "fix": "fix",
                "check": "check",
                "generate": "generate",
                "execute": "execute",
            }
            role = role_map.get(request.op, request.op)
            
            # Hubから複数候補を取得
            try:
                resp = requests.get(
                    f"{HUB_API_URL}/hub/select_multi",
                    params={"role": role, "limit": multi_candidates},
                    timeout=5
                )
                resp.raise_for_status()
                data = resp.json()
                
                if data.get("status") == "ok":
                    candidates = data.get("candidates", [])
                    mini_names = []
                    mini_candidates_info = []
                    for candidate in candidates:
                        mini_id = candidate.get("mini_id", "")
                        port = candidate.get("port")
                        host = candidate.get("host", "127.0.0.1")
                        url = f"http://{host}:{port}"
                        
                        mini_names.append(mini_id)
                        mini_candidates_info.append({
                            "mini_id": mini_id,
                            "port": port,
                            "host": host,
                            "url": url,
                            "role": candidate.get("role", ""),
                            "metadata": candidate.get("metadata", {})
                        })
                    
                    logger.info(
                        f"[Commander] Retrieved {len(mini_names)} candidates for integration: "
                        f"{mini_names}"
                    )
            except Exception as e:
                logger.warning(f"[Commander] Failed to get multi candidates: {e}, using single mini")
                mini_candidates_info = []
        
        # Mini にリクエストを送信（統合対応版）
        if mini_names and len(mini_names) > 1:
            # 候補情報をZeroTokenRouterに渡すために、一時的に属性に設定
            _zero_token_router._current_candidates_info = mini_candidates_info
            
            try:
                response = _zero_token_router.dispatch_with_integration(
                    request,
                    mini_names=mini_names,
                    integration_strategy=integration_strategy,
                    use_integration=True
                )
            finally:
                # クリーンアップ
                if hasattr(_zero_token_router, '_current_candidates_info'):
                    delattr(_zero_token_router, '_current_candidates_info')
        else:
            response = _zero_token_router.dispatch(request)
        
        # ルーティング
        route_result = _zero_token_router.route(response)
        
        # op="clarify"の場合は、target_miniを強制的に"clarify"に設定（研究者Commanderのペナルティテスト用）
        if request.op == "clarify" and route_result.target_mini != "clarify":
            # route_resultはPydanticモデルなので、新しいインスタンスを作成
            route_dict = route_result.dict() if hasattr(route_result, 'dict') else route_result.model_dump()
            route_dict["target_mini"] = "clarify"
            # actionは"check"のまま（ZeroTokenRouteResultのLiteral型制約のため）
            route_dict["reason"] = f"Force clarify routing for op='clarify' (original: {route_result.reason})"
            route_result = ZeroTokenRouteResult(**route_dict)
        
        return {
            "status": "ok",
            "response": response.dict() if hasattr(response, 'dict') else response.model_dump(),
            "route": route_result.dict() if hasattr(route_result, 'dict') else route_result.model_dump(),
            "integration_used": use_integration and mini_names and len(mini_names) > 1,
            "candidates_count": len(mini_names) if mini_names else 1,
        }
    except Exception as e:
        logger.error(f"[Commander] Zero-Token routing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Zero-Token routing failed: {str(e)}"
        )


# ====== Multi-Commander Router の初期化 ======
_multi_commander_router = None
try:
    from .multi_commander_router import MultiCommanderRouter
    _multi_commander_router = MultiCommanderRouter()
    logger.info(f"[Commander] MultiCommanderRouter initialized with {len(_multi_commander_router.clients)} commanders")
except ImportError:
    try:
        from no_stall_ai.no_stall.multi_commander_router import MultiCommanderRouter
        _multi_commander_router = MultiCommanderRouter()
        logger.info(f"[Commander] MultiCommanderRouter initialized (absolute import) with {len(_multi_commander_router.clients)} commanders")
    except Exception as e:
        logger.error(f"[Commander] MultiCommanderRouter initialization failed: {e}", exc_info=True)
except Exception as e:
    logger.error(f"[Commander] MultiCommanderRouter initialization failed: {e}", exc_info=True)


@app.post("/multi/zero_token/route")
async def multi_zero_token_route(
    request: ZeroTokenRequest
) -> Dict[str, Any]:
    """
    複数Commanderの合議制ルーティングエンドポイント
    
    Commander A/B に同時にリクエストを送り、残差スコアベースで最適案を選択
    
    Parameters
    ----------
    request : ZeroTokenRequest
        ゼロトークンリクエスト
    
    Returns
    -------
    Dict[str, Any]
        最適なルーティング結果とメタ情報
    """
    if not _multi_commander_router:
        logger.error("[Commander] Multi-Commander Router not initialized")
        raise HTTPException(
            status_code=503,
            detail=f"Multi-Commander Router not available. Check logs for initialization errors."
        )
    
    logger.info(f"[Commander] /multi/zero_token/route called: op={request.op}, intent={request.intent}")
    
    try:
        logger.info(f"[Commander] Calling _multi_commander_router.route()...")
        route_result, winner, candidates_stats = await _multi_commander_router.route(request)
        logger.info(f"[Commander] _multi_commander_router.route() returned: winner={winner}")
        
        # メタ情報を取得（proposalsの統計情報）
        route_dict = route_result.dict() if hasattr(route_result, 'dict') else route_result.model_dump()
        
        response_payload = {
            "status": "ok",
            "route": route_dict,
            "multi_commander": True,
            "winner": winner,
            "candidates": candidates_stats,
        }
        
        # PDCA: 実行記録を記録（Evaluation/Improvementは後から有効化）
        logger.info(f"[PDCA] Attempting to log execution: winner={winner}")
        try:
            from no_stall.pdca_integration import pdca_from_multi_route
            logger.info(f"[PDCA] Import successful, calling pdca_from_multi_route...")
            pdca_from_multi_route(
                request=request,
                route_result=route_result,
                winner=winner,
                candidates=candidates_stats,
            )
            logger.info(f"[PDCA] pdca_from_multi_route completed")
        except Exception as e:
            logger.warning(f"[PDCA] execution logging failed: {e}", exc_info=True)
        
        return JSONResponse(response_payload)
    except RuntimeError as e:
        logger.error(f"[Commander] Multi-Commander routing failed: {e}")
        raise HTTPException(
            status_code=503,
            detail=f"Multi-Commander routing failed: {str(e)}"
        )
    except Exception as e:
        logger.error(f"[Commander] Multi-Commander routing error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Multi-Commander routing error: {str(e)}"
        )


@app.post("/backward_replay/analyze")
async def backward_replay_analyze(
    task_id: str
) -> Dict[str, Any]:
    """
    逆再生分析を実行
    
    Parameters
    ----------
    task_id : str
        タスクID
    
    Returns
    -------
    Dict[str, Any]
        分析結果
    """
    try:
        from .backward_replay import get_replay_analyzer
        analyzer = get_replay_analyzer()
        
        analysis = analyzer.analyze_backward(task_id)
        
        if not analysis:
            raise HTTPException(
                status_code=404,
                detail=f"Task {task_id} not found or analysis failed"
            )
        
        return {
            "status": "ok",
            "task_id": analysis.task_id,
            "anomaly_points": analysis.anomaly_points,
            "residual_spikes": analysis.residual_spikes,
            "decision_divergence": analysis.decision_divergence,
            "root_cause": analysis.root_cause,
            "recommendations": analysis.recommendations,
        }
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail="BackwardReplay analyzer not available"
        )
    except Exception as e:
        logger.error(f"[Commander] BackwardReplay analysis failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"BackwardReplay analysis failed: {str(e)}"
        )


@app.get("/backward_replay/recent")
async def backward_replay_recent(
    limit: int = 10,
    quality_filter: Optional[str] = None
) -> Dict[str, Any]:
    """
    最近のタスクを逆再生分析
    
    Parameters
    ----------
    limit : int
        分析するタスク数
    quality_filter : Optional[str]
        品質フィルタ（"good", "ok", "partial", "failure"）
    
    Returns
    -------
    Dict[str, Any]
        分析結果のリスト
    """
    try:
        from .backward_replay import get_replay_analyzer
        analyzer = get_replay_analyzer()
        
        analyses = analyzer.analyze_recent_tasks(limit=limit, quality_filter=quality_filter)
        
        return {
            "status": "ok",
            "count": len(analyses),
            "analyses": [
                {
                    "task_id": a.task_id,
                    "anomaly_points_count": len(a.anomaly_points),
                    "residual_spikes_count": len(a.residual_spikes),
                    "decision_divergence_count": len(a.decision_divergence),
                    "root_cause": a.root_cause,
                    "recommendations": a.recommendations,
                }
                for a in analyses
            ]
        }
    except ImportError:
        raise HTTPException(
            status_code=503,
            detail="BackwardReplay analyzer not available"
        )
    except Exception as e:
        logger.error(f"[Commander] BackwardReplay recent analysis failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"BackwardReplay recent analysis failed: {str(e)}"
        )


@app.get("/experience_curve/scores")
async def get_experience_curve_scores() -> Dict[str, Any]:
    """
    ExperienceCurveの現在のスコア状態を取得
    
    Returns
    -------
    Dict[str, Any]
        Miniスコア、シナジースコア、戦略スコア
    """
    if not ZERO_TOKEN_AVAILABLE or not _zero_token_router:
        raise HTTPException(
            status_code=503,
            detail="Zero-Token Router not available"
        )
    
    try:
        # ZeroTokenRouterからExperienceCurveを取得
        try:
            from .commander_zero_token import _get_experience_curve
        except ImportError:
            try:
                from no_stall.commander_zero_token import _get_experience_curve
            except ImportError:
                from no_stall_ai.no_stall.commander_zero_token import _get_experience_curve
        
        experience_curve = _get_experience_curve()
        
        if not experience_curve:
            # ExperienceCurveが初期化されていない場合は、直接初期化を試みる
            try:
                from ..experience_curve.experience_curve_core import ExperienceCurveCore
                from ..experience_curve.experience_logger import ExperienceLogger
            except ImportError:
                try:
                    from no_stall.experience_curve.experience_curve_core import ExperienceCurveCore
                    from no_stall.experience_curve.experience_logger import ExperienceLogger
                except ImportError:
                    from no_stall_ai.no_stall.experience_curve.experience_curve_core import ExperienceCurveCore
                    from no_stall_ai.no_stall.experience_curve.experience_logger import ExperienceLogger
            
            try:
                logger_instance = ExperienceLogger()
                experience_curve = ExperienceCurveCore(logger=logger_instance)
                # 既存ログから経験を読み込み
                update_result = experience_curve.update_from_logs(limit=1000)
                logger.info(
                    f"[Commander] ExperienceCurve initialized directly: "
                    f"minis={update_result.get('updated_minis', 0)}, "
                    f"synergies={update_result.get('updated_synergies', 0)}, "
                    f"strategies={update_result.get('updated_strategies', 0)}"
                )
            except Exception as e:
                logger.error(f"[Commander] Failed to initialize ExperienceCurve directly: {e}")
                import traceback
                logger.error(traceback.format_exc())
                return {
                    "status": "error",
                    "message": f"ExperienceCurve initialization failed: {str(e)}"
                }
        
        # ログを再読み込みしてスコアを更新
        try:
            update_result = experience_curve.update_from_logs(limit=1000)
            logger.info(
                f"[Commander] ExperienceCurve updated: "
                f"minis={update_result.get('updated_minis', 0)}, "
                f"synergies={update_result.get('updated_synergies', 0)}, "
                f"strategies={update_result.get('updated_strategies', 0)}"
            )
        except Exception as e:
            logger.warning(f"[Commander] Failed to update ExperienceCurve: {e}")
        
        # スコアを取得
        mini_scores = {}
        for mini_name, task_scores in experience_curve.mini_scores.items():
            mini_scores[mini_name] = dict(task_scores)
        
        synergy_scores = {}
        for (mini1, mini2), score in experience_curve.synergy_scores.items():
            key = f"{mini1} × {mini2}"
            synergy_scores[key] = float(score)
        
        strategy_scores = {}
        for strategy, task_scores in experience_curve.strategy_scores.items():
            strategy_scores[strategy] = dict(task_scores)
        
        return {
            "status": "ok",
            "mini_scores": mini_scores,
            "synergy_scores": synergy_scores,
            "strategy_scores": strategy_scores,
            "summary": {
                "total_minis": len(mini_scores),
                "total_synergies": len(synergy_scores),
                "total_strategies": len(strategy_scores),
            }
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to get ExperienceCurve scores: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get ExperienceCurve scores: {str(e)}"
        )


@app.post("/zero_token/loop")
async def zero_token_loop(request: ZeroTokenRequest, max_iterations: int = 10) -> Dict[str, Any]:
    """
    ゼロトークン通信ループ実行エンドポイント
    
    初期リクエストから自動的にループを実行する
    """
    # リクエスト情報をログに記録
    try:
        request_dict = request.model_dump() if hasattr(request, 'model_dump') else request.dict()
        logger.info(f"[zero_token/loop] Request received: op={request.op}, intent={request.intent}, max_iterations={max_iterations}")
        logger.info(f"[zero_token/loop] Request dict keys: {list(request_dict.keys())}")
    except Exception as e:
        logger.error(f"[zero_token/loop] Failed to dump request: {e}")
        request_dict = {}
    
    if not ZERO_TOKEN_AVAILABLE or not _zero_token_router:
        logger.error(f"[zero_token/loop] ZeroTokenRouter not available: ZERO_TOKEN_AVAILABLE={ZERO_TOKEN_AVAILABLE}, router={_zero_token_router is not None}")
        raise HTTPException(
            status_code=503,
            detail="Zero-Token Router not available"
        )
    
    # ループロガーの初期化
    try:
        from .loop_logger import LoopLogger
        loop_logger = LoopLogger()
        loop_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:8]}"
        logger.info(f"[zero_token/loop] LoopLogger initialized, loop_id: {loop_id}")
    except ImportError as e:
        loop_logger = None
        loop_id = None
        logger.warning(f"[zero_token/loop] LoopLogger not available: {e}")
    except Exception as e:
        loop_logger = None
        loop_id = None
        logger.warning(f"[zero_token/loop] LoopLogger initialization failed: {e}")
    
    start_time = time.time()
    
    try:
        # execute_loop は (history, step_durations, pattern_usage) のタプルを返す
        logger.info(f"[zero_token/loop] Calling execute_loop: op={request.op}, intent={request.intent}, max_iterations={max_iterations}")
        logger.info(f"[zero_token/loop] ZeroTokenRouter type: {type(_zero_token_router)}")
        
        if not _zero_token_router:
            raise ValueError("ZeroTokenRouter is not initialized")
        
        logger.info(f"[zero_token/loop] execute_loop start")
        result = _zero_token_router.execute_loop(request, max_iterations=max_iterations)
        logger.info(f"[zero_token/loop] execute_loop completed: result_type={type(result)}, is_tuple={isinstance(result, tuple)}, len={len(result) if isinstance(result, tuple) else 'N/A'}")
        
        plan_info = None
        zero_token_stats = None
        if isinstance(result, tuple):
            if len(result) == 5:
                history, step_durations, pattern_usage, plan_info, zero_token_stats = result
            elif len(result) == 4:
                history, step_durations, pattern_usage, plan_info = result
            elif len(result) == 3:
                history, step_durations, pattern_usage = result
                plan_info = None
            elif len(result) == 2:
                history, step_durations = result
                pattern_usage = None
                plan_info = None
            else:
                history = result[0] if result else []
                step_durations = None
                pattern_usage = None
                plan_info = None
        else:
            # 後方互換性: タプルでない場合は history のみ
            history = result
            step_durations = None
            pattern_usage = None
            plan_info = None
        
        logger.info(f"[Commander] History extracted: len={len(history)}")
        
        # Pydantic v2 互換性: model_dump() を優先、なければ dict()
        history_dicts = []
        for i, resp in enumerate(history):
            try:
                if hasattr(resp, 'model_dump'):
                    history_dicts.append(resp.model_dump())
                elif hasattr(resp, 'dict'):
                    history_dicts.append(resp.dict())
                else:
                    # dict やその他の型の場合
                    history_dicts.append(resp if isinstance(resp, dict) else {"result": "ok", "data": str(resp)})
            except Exception as e:
                logger.error(f"[Commander] Failed to convert response {i} to dict: {e}")
                history_dicts.append({"result": "error", "error": str(e)})
        
        # 実行時間を計算
        duration_ms = (time.time() - start_time) * 1000
        
        # 最終ステータスを判定
        final_status = "done"
        if history_dicts:
            last_step = history_dicts[-1]
            if last_step.get("result") == "error" and last_step.get("next") == "abort":
                final_status = "abort"
            elif len(history_dicts) >= max_iterations:
                final_status = "max_iterations"
            elif last_step.get("next") == "done":
                final_status = "done"
            else:
                final_status = "incomplete"
        
        # ループログを記録
        if loop_logger and loop_id:
            try:
                initial_request_dict = request.model_dump() if hasattr(request, 'model_dump') else request.dict()
                # routing_profileを取得（ZeroTokenRouterから）
                routing_profile = "unknown"
                if _zero_token_router:
                    if hasattr(_zero_token_router, '_routing_profile'):
                        routing_profile = _zero_token_router._routing_profile
                    elif hasattr(_zero_token_router, 'base_router') and hasattr(_zero_token_router.base_router, '_routing_profile'):
                        routing_profile = _zero_token_router.base_router._routing_profile
                
                loop_logger.log_loop(
                    loop_id=loop_id,
                    initial_request=initial_request_dict,
                    history=history_dicts,
                    final_status=final_status,
                    duration_ms=duration_ms,
                    metadata={
                        "max_iterations": max_iterations,
                        "actual_iterations": len(history_dicts),
                        "plan": plan_info,  # Plan情報をメタデータに含める
                        "zero_token_stats": zero_token_stats,  # ZeroToken v2統計
                        "routing_profile": routing_profile,  # ルーティングプロファイル
                    },
                    step_durations=step_durations,
                    pattern_usage=pattern_usage,
                    plan=plan_info,
                )
                
                # パターン分析と警告検出（非同期で実行）
                try:
                    from .loop_analyzer import LoopAnalyzer
                    analyzer = LoopAnalyzer(loop_logger=loop_logger)
                    # 最新のループを分析してパターンを登録
                    analyzer.analyze_loops(limit=50, auto_register_patterns=True)
                except Exception as e:
                    logger.debug(f"[Commander] Pattern analysis skipped: {e}")
            except Exception as e:
                logger.warning(f"[Commander] Failed to log loop: {e}")
        
        # Answer Poolに最終回答を蓄積
        if ANSWER_POOL_AVAILABLE and get_answer_pool and history_dicts:
            try:
                last_step = history_dicts[-1]
                # 最後のステップが成功している場合のみAnswerPoolに追加
                if last_step.get("result") == "ok" or last_step.get("result") != "error":
                    answer_pool = get_answer_pool()
                    # Mini IDを抽出（history_dictsから）
                    mini_id = last_step.get("mini_id", "unknown")
                    service_type = last_step.get("service_type", "unknown")
                    instance_id = last_step.get("instance_id", "unknown")
                    
                    # commander_config.jsonからID情報を取得（フォールバック）
                    if service_type == "unknown" or instance_id == "unknown":
                        try:
                            from pathlib import Path
                            config_path = BASE / "configs" / "commander_config.json"
                            if config_path.exists():
                                with open(config_path, "r", encoding="utf-8") as f:
                                    config = json.load(f)
                                # mini_idからMini名を推測
                                for mini_name, mini_config in config.items():
                                    if mini_name.endswith("Mini"):
                                        op_name = mini_name.replace("Mini", "").lower()
                                        if op_name in mini_id or mini_id in op_name:
                                            service_type = mini_config.get("service_type", service_type)
                                            instance_id = mini_config.get("instance_id", instance_id)
                                            break
                        except Exception as e:
                            logger.debug(f"[Commander] Failed to load ID from config: {e}")
                    
                    final_answer_data = {
                        "mini_id": mini_id,
                        "service_type": service_type,
                        "instance_id": instance_id,
                        "confidence": last_step.get("confidence", 0.0),
                        "content": last_step.get("data", {}).get("result", "") if isinstance(last_step.get("data"), dict) else str(last_step.get("data", "")),
                        "metadata": last_step.get("data", {}),
                    }
                    answer_pool.add_answer(final_answer_data)
                    logger.info(f"[Commander] Answer added to pool from {mini_id} (service_type={service_type}, instance_id={instance_id})")
            except Exception as e:
                logger.warning(f"[Commander] Failed to add answer to AnswerPool: {e}")
        
        # Evolution Log Centerに統合イベントを記録
        try:
            from .evolution_log_center import EvolutionLogCenter
            _evolution_log_center = EvolutionLogCenter()
            if history_dicts:
                last_step = history_dicts[-1]
                _evolution_log_center.log_integration_event(
                    generation=len(history_dicts),
                    answers=[
                        {
                            "id": last_step.get("mini_id", "unknown"),
                            "service_type": last_step.get("service_type", "unknown"),
                            "instance_id": last_step.get("instance_id", "unknown"),
                            "confidence": last_step.get("confidence", 0.0),
                            "elo": elo_ratings.get(last_step.get("mini_id", "unknown"), 1500.0)
                        }
                    ],
                    integrated_summary_length=len(str(last_step.get("data", {}))),
                    pollution_score=0.0,
                    next_mini=final_status,
                    outcome=final_status,
                    metadata={"loop_id": loop_id, "iterations": len(history_dicts)}
                )
        except ImportError:
            pass  # Evolution Log Centerが利用不可の場合はスキップ
        except Exception as e:
            logger.debug(f"[Commander] Failed to log evolution event: {e}")
        
        return {
            "status": "ok",
            "loop_id": loop_id,
            "history": history_dicts,
            "iterations": len(history_dicts),
            "final_status": final_status,
            "duration_ms": duration_ms,
        }
    except Exception as e:
        logger.error(f"[Commander] Zero-Token loop failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Zero-Token loop failed: {str(e)}"
        )


# ====== Zero-Token Communication Endpoints ======
@app.post("/zero_token/route")
async def zero_token_route(
    request: ZeroTokenRequest,
    use_integration: bool = False,
    integration_strategy: str = "weighted_majority",
    multi_candidates: int = 0
) -> Dict[str, Any]:
    """
    ゼロトークン通信ルーティングエンドポイント（複数Mini協力推論対応）
    
    Commander が記号ベースで Mini 間をルーティングする
    
    Parameters
    ----------
    use_integration : bool
        複数Miniの協力推論を使用するか（デフォルト: False）
    integration_strategy : str
        統合戦略 ("weighted_majority", "consensus", "best_confidence", "weighted_average")
    multi_candidates : int
        使用する候補数（0の場合は単一選択、1以上の場合はその数だけ並列実行）
    """
    if not ZERO_TOKEN_AVAILABLE or not _zero_token_router:
        raise HTTPException(
            status_code=503,
            detail="Zero-Token Router not available"
        )
    
    try:
        mini_names = None
        
        # 複数候補を使用する場合
        if use_integration and multi_candidates > 1:
            # opからroleを推測
            role_map = {
                "clarify": "clarification_specialist",
                "fix": "fix",
                "check": "check",
                "generate": "generate",
                "execute": "execute",
            }
            role = role_map.get(request.op, request.op)
            
            # Hubから複数候補を取得
            try:
                resp = requests.get(
                    f"{HUB_API_URL}/hub/select_multi",
                    params={"role": role, "limit": multi_candidates},
                    timeout=5
                )
                resp.raise_for_status()
                data = resp.json()
                
                if data.get("status") == "ok":
                    candidates = data.get("candidates", [])
                    mini_names = []
                    for candidate in candidates:
                        mini_id = candidate.get("mini_id", "")
                        mini_names.append(mini_id)
                    
                    logger.info(
                        f"[Commander] Retrieved {len(mini_names)} candidates for integration: "
                        f"{mini_names}"
                    )
            except Exception as e:
                logger.warning(f"[Commander] Failed to get multi candidates: {e}, using single mini")
        
        # Mini にリクエストを送信（統合対応版）
        if mini_names and len(mini_names) > 1:
            response = _zero_token_router.dispatch_with_integration(
                request,
                mini_names=mini_names,
                integration_strategy=integration_strategy,
                use_integration=True
            )
        else:
            response = _zero_token_router.dispatch(request)
        
        # ルーティング
        route_result = _zero_token_router.route(response)
        
        return {
            "status": "ok",
            "response": response.dict() if hasattr(response, 'dict') else response.model_dump(),
            "route": route_result.dict() if hasattr(route_result, 'dict') else route_result.model_dump(),
            "integration_used": use_integration and mini_names and len(mini_names) > 1,
            "candidates_count": len(mini_names) if mini_names else 1,
        }
    except Exception as e:
        logger.error(f"[Commander] Zero-Token routing failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Zero-Token routing failed: {str(e)}"
        )


@app.post("/zero_token/loop")
async def zero_token_loop(request: ZeroTokenRequest, max_iterations: int = 10) -> Dict[str, Any]:
    """
    ゼロトークン通信ループ実行エンドポイント
    
    初期リクエストから自動的にループを実行する
    """
    if not ZERO_TOKEN_AVAILABLE or not _zero_token_router:
        raise HTTPException(
            status_code=503,
            detail="Zero-Token Router not available"
        )
    
    try:
        history = _zero_token_router.execute_loop(request, max_iterations=max_iterations)
        
        return {
            "status": "ok",
            "history": [resp.model_dump() if hasattr(resp, 'model_dump') else resp.dict() for resp in history],
            "iterations": len(history),
        }
    except Exception as e:
        logger.error(f"[Commander] Zero-Token loop failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Zero-Token loop failed: {str(e)}"
        )


@app.get("/commander/health")
async def health():
    """ヘルスチェック"""
    return {
        "status": "ok",
        "service": "commander",
        "parallel_dispatcher": _parallel_dispatcher is not None,  # 実際の状態を返す
        "parallel_dispatcher_available": PARALLEL_DISPATCHER_AVAILABLE,
        "force_disable": PARALLEL_DISPATCHER_FORCE_DISABLE if 'PARALLEL_DISPATCHER_FORCE_DISABLE' in globals() else False
    }


@app.get("/commander/minis/status")
async def minis_status():
    """Miniステータスを取得"""
    return get_minis_status()


@app.get("/commander/stress/status")
async def stress_status():
    """StressHarnessMiniの耐久性指標を取得"""
    try:
        resp = requests.get(f"{STRESS_HARNESS_URL}/summary", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        return {
            "status": "ok",
            "stress_harness": data,
            "stress_harness_url": STRESS_HARNESS_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to StressHarnessMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to StressHarnessMini: {str(e)}",
            "stress_harness_url": STRESS_HARNESS_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting stress status: {e}")
        return {
            "status": "error",
            "message": str(e),
            "stress_harness_url": STRESS_HARNESS_URL
        }


@app.get("/commander/patch/status")
async def patch_status():
    """PatchMiniの修復分析とLifePack情報を取得"""
    try:
        # 最新の分析結果を取得
        analyze_resp = requests.get(f"{PATCH_MINI_URL}/analyze", timeout=5)
        analyze_resp.raise_for_status()
        analyze_data = analyze_resp.json()
        
        # 統計情報を取得
        stats_resp = requests.get(f"{PATCH_MINI_URL}/statistics", timeout=5)
        stats_data = stats_resp.json() if stats_resp.status_code == 200 else {}
        
        # 最新5件の分析履歴を取得
        latest_resp = requests.get(f"{PATCH_MINI_URL}/latest?count=5", timeout=5)
        latest_data = latest_resp.json() if latest_resp.status_code == 200 else {}
        
        return {
            "status": "ok",
            "patch_mini": {
                "analysis": analyze_data,
                "statistics": stats_data.get("statistics", {}),
                "latest": latest_data.get("latest_analysis", [])
            },
            "patch_mini_url": PATCH_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to PatchMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to PatchMini: {str(e)}",
            "patch_mini_url": PATCH_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting patch status: {e}")
        return {
            "status": "error",
            "message": str(e),
            "patch_mini_url": PATCH_MINI_URL
        }


@app.get("/commander/boot/control")
async def boot_control(mode: str = "status"):
    """
    BootFlowMini経由で全Miniの起動制御
    
    Parameters
    ----------
    mode : str
        - "start": 全Miniを起動
        - "restart_failed": 停止しているMiniを再起動
        - "status": 全Miniのステータスを取得（デフォルト）
    
    Returns
    -------
    Dict[str, Any]
        起動結果またはステータス
    """
    try:
        if mode == "start":
            resp = requests.get(f"{BOOT_FLOW_URL}/start", timeout=30)
            resp.raise_for_status()
            data = resp.json()
            logger.info(f"[Commander] BootFlow: Started {data.get('success_count', 0)}/{data.get('total_count', 0)} minis")
            return {
                "status": "ok",
                "mode": "start",
                "boot_flow": data,
                "boot_flow_url": BOOT_FLOW_URL
            }
        elif mode == "restart_failed":
            resp = requests.get(f"{BOOT_FLOW_URL}/restart_failed", timeout=30)
            resp.raise_for_status()
            data = resp.json()
            logger.info(f"[Commander] BootFlow: Restarted {data.get('success_count', 0)}/{data.get('total_count', 0)} failed minis")
            return {
                "status": "ok",
                "mode": "restart_failed",
                "boot_flow": data,
                "boot_flow_url": BOOT_FLOW_URL
            }
        else:  # status
            resp = requests.get(f"{BOOT_FLOW_URL}/status", timeout=5)
            resp.raise_for_status()
            data = resp.json()
            return {
                "status": "ok",
                "mode": "status",
                "boot_flow": data,
                "boot_flow_url": BOOT_FLOW_URL
            }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to BootFlowMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to BootFlowMini: {str(e)}",
            "boot_flow_url": BOOT_FLOW_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error in boot control: {e}")
        return {
            "status": "error",
            "message": str(e),
            "boot_flow_url": BOOT_FLOW_URL
        }


@app.get("/commander/qa/status")
async def qa_status():
    """QAMiniの品質保証レポートを取得"""
    try:
        resp = requests.get(f"{QA_MINI_URL}/qa/report", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        qa_report = data.get("qa_report", {})
        quality_score = qa_report.get("overall_quality_score", 0)
        
        # 主要指標を抽出
        summary = {
            "overall_quality_score": quality_score,
            "uptime_percent": qa_report.get("uptime_percent"),
            "avg_latency_ms": qa_report.get("avg_latency_ms"),
            "durability_score": qa_report.get("durability_score"),
            "learning_depth": qa_report.get("learning_depth"),
            "top_issue_category": qa_report.get("top_issue_category"),
            "repair_count": qa_report.get("repair_count", 0),
            "restart_count": qa_report.get("restart_count", 0),
            "timestamp": qa_report.get("timestamp"),
        }
        
        return {
            "status": "ok",
            "qa_summary": summary,
            "full_report": qa_report,
            "qa_mini_url": QA_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to QAMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to QAMini: {str(e)}",
            "qa_mini_url": QA_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting QA status: {e}")
        return {
            "status": "error",
            "message": str(e),
            "qa_mini_url": QA_MINI_URL
        }


@app.get("/commander/guard/scan")
async def guard_scan(
    input: str,
    source: str = "commander",
    check_resources: bool = True
):
    """
    GuardMini経由で入力文字列をスキャン
    
    Parameters
    ----------
    input : str
        スキャンする入力文字列
    source : str
        入力元（Mini名など）
    check_resources : bool
        リソース監視を有効にするか
    
    Returns
    -------
    Dict[str, Any]
        スキャン結果
    """
    try:
        resp = requests.get(
            f"{GUARD_MINI_URL}/scan",
            params={
                "input": input,
                "source": source,
                "check_resources": check_resources
            },
            timeout=5
        )
        resp.raise_for_status()
        data = resp.json()
        
        result = data.get("result", {})
        action = result.get("action", "unknown")
        detections = result.get("detections", [])
        
        # ブロックされた場合は警告ログ
        if action == "blocked":
            logger.warning(
                f"[Commander] GuardMini blocked input from {source}: "
                f"detections={detections}"
            )
        
        return {
            "status": "ok",
            "guard_result": result,
            "guard_mini_url": GUARD_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to GuardMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to GuardMini: {str(e)}",
            "guard_mini_url": GUARD_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error in guard scan: {e}")
        return {
            "status": "error",
            "message": str(e),
            "guard_mini_url": GUARD_MINI_URL
        }


@app.get("/commander/guard/statistics")
async def guard_statistics():
    """GuardMiniの脅威検知統計を取得"""
    try:
        resp = requests.get(f"{GUARD_MINI_URL}/statistics", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        return {
            "status": "ok",
            "guard_statistics": data.get("statistics", {}),
            "guard_mini_url": GUARD_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to GuardMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to GuardMini: {str(e)}",
            "guard_mini_url": GUARD_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting guard statistics: {e}")
        return {
            "status": "error",
            "message": str(e),
            "guard_mini_url": GUARD_MINI_URL
        }


@app.get("/commander/audit/status")
async def audit_status():
    """MetaAuditMiniの監査ステータスを取得"""
    try:
        resp = requests.get(f"{META_AUDIT_URL}/audit/status", timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        audit_data = data.get("audit", {})
        meta_analysis = audit_data.get("meta_analysis", {})
        
        # 異常スコアに基づいて警告ログ
        anomaly_score = meta_analysis.get("anomaly_score", 0)
        overall_health = meta_analysis.get("overall_health", "unknown")
        
        if overall_health == "critical":
            logger.error(f"[Commander] MetaAudit: Critical health status (score: {anomaly_score})")
        elif overall_health == "warning":
            logger.warning(f"[Commander] MetaAudit: Warning health status (score: {anomaly_score})")
        
        return {
            "status": "ok",
            "meta_audit": audit_data,
            "meta_audit_url": META_AUDIT_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to MetaAuditMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to MetaAuditMini: {str(e)}",
            "meta_audit_url": META_AUDIT_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting audit status: {e}")
        return {
            "status": "error",
            "message": str(e),
            "meta_audit_url": META_AUDIT_URL
        }


@app.get("/commander/audit/history")
async def audit_history(count: int = 10):
    """MetaAuditMiniの監査履歴を取得"""
    try:
        resp = requests.get(f"{META_AUDIT_URL}/audit/history?count={count}", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        return {
            "status": "ok",
            "audit_history": data.get("history", []),
            "meta_audit_url": META_AUDIT_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to MetaAuditMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to MetaAuditMini: {str(e)}",
            "meta_audit_url": META_AUDIT_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting audit history: {e}")
        return {
            "status": "error",
            "message": str(e),
            "meta_audit_url": META_AUDIT_URL
        }


@app.get("/commander/audit/calibration")
async def get_calibration():
    """保存された校正プロファイルを取得"""
    try:
        resp = requests.get(f"{META_AUDIT_URL}/audit/calibration", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        return {
            "status": "ok",
            "calibration": data.get("calibration", {}),
            "meta_audit_url": META_AUDIT_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to MetaAuditMini (calibration): {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to MetaAuditMini: {str(e)}",
            "meta_audit_url": META_AUDIT_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting calibration: {e}")
        return {
            "status": "error",
            "message": str(e),
            "meta_audit_url": META_AUDIT_URL
        }


@app.post("/commander/audit/save_calibration")
async def save_calibration(request: Dict[str, Any] = Body(None)):
    """Adaptive成功率に基づいて校正プロファイルを保存（α値の指定も可能）"""
    try:
        # リクエストボディからα値とmanualフラグを取得（オプション）
        alpha = None
        manual = False
        if request and isinstance(request, dict):
            alpha = request.get("alpha")
            manual = request.get("manual", False)
        
        # MetaAuditMiniにリクエスト送信
        json_data = {}
        if alpha is not None:
            json_data["alpha"] = float(alpha)
        if manual:
            json_data["manual"] = True
        
        resp = requests.post(
            f"{META_AUDIT_URL}/audit/save_calibration",
            json=json_data if json_data else None,
            timeout=10
        )
        resp.raise_for_status()
        data = resp.json()
        
        calibration = data.get("calibration", {})
        optimal_threshold = calibration.get("optimal_threshold", 70.0)
        avg_success_rate = calibration.get("avg_success_rate", 0.0)
        ema_alpha = calibration.get("ema_alpha", 0.3)
        auto_alpha = calibration.get("auto_alpha", True)
        
        mode_text = "手動" if not auto_alpha else "自動"
        logger.info(
            f"[Commander] Calibration profile saved: "
            f"optimal_threshold={optimal_threshold:.1f}, avg_success_rate={avg_success_rate:.1f}%, "
            f"ema_alpha={ema_alpha:.2f}, mode={mode_text}"
        )
        
        # ReasoningLogMiniに思考トレースを記録
        log_reasoning(
            mini_name="MetaAuditMini",
            task="save_calibration",
            input_data={
                "alpha": alpha,
                "manual": manual,
                "request_source": "commander"
            },
            result={
                "decision": f"calibration_saved_{mode_text}",
                "optimal_threshold": optimal_threshold,
                "avg_success_rate": avg_success_rate,
                "ema_alpha": ema_alpha,
                "auto_alpha": auto_alpha
            },
            context={
                "raw_success_rate": calibration.get("raw_success_rate"),
                "raw_threshold": calibration.get("raw_threshold"),
                "success_rate_std_dev": calibration.get("success_rate_std_dev"),
                "timestamp": calibration.get("timestamp")
            }
        )
        
        return {
            "status": "ok",
            "calibration": calibration,
            "meta_audit_url": META_AUDIT_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to MetaAuditMini (save_calibration): {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to MetaAuditMini: {str(e)}",
            "meta_audit_url": META_AUDIT_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error saving calibration: {e}")
        return {
            "status": "error",
            "message": str(e),
            "meta_audit_url": META_AUDIT_URL
        }


@app.post("/commander/exec/run")
async def exec_run(
    prompt: str = Body(..., description="推論プロンプト"),
    engine: str = Body("local", description="エンジン名（local, gpt, gemini, claude）"),
    api_key: Optional[str] = Body(None, description="APIキー（必要に応じて）"),
    safe_mode: bool = Body(True, description="安全モード（Guard経由）")
):
    """
    ExecutionMini経由で外部推論を実行
    
    Parameters
    ----------
    prompt : str
        推論プロンプト
    engine : str
        エンジン名
    api_key : Optional[str]
        APIキー
    safe_mode : bool
        安全モード
    
    Returns
    -------
    Dict[str, Any]
        実行結果
    """
    try:
        payload = {
            "input": prompt,
            "prompt": prompt
        }
        
        params = {
            "engine": engine,
            "safe_mode": safe_mode
        }
        
        if api_key:
            params["api_key"] = api_key
        
        resp = requests.post(
            f"{EXECUTION_MINI_URL}/execute",
            json=payload,
            params=params,
            timeout=60
        )
        resp.raise_for_status()
        data = resp.json()
        
        # 検証結果をログ
        verification = data.get("verification", {})
        if not verification.get("safe", False):
            logger.warning(
                f"[Commander] ExecutionMini verification failed: "
                f"engine={engine}, safe={verification.get('safe')}"
            )
        
        # ReasoningLogMiniに思考トレースを記録
        log_reasoning(
            mini_name="ExecutionMini",
            task="execute_task",
            input_data={
                "prompt": prompt[:200],  # 長すぎる場合は切り詰め
                "engine": engine,
                "safe_mode": safe_mode
            },
            result={
                "status": "ok",
                "decision": "execute_completed",
                "verification_safe": verification.get("safe", False),
                "output": data.get("output", "")[:200] if isinstance(data.get("output"), str) else data.get("output")
            },
            context={
                "engine": engine,
                "safe_mode": safe_mode,
                "verification": verification,
                "timestamp": datetime.now().isoformat(timespec="seconds")
            }
        )
        
        return {
            "status": "ok",
            "exec_result": data,
            "execution_mini_url": EXECUTION_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.error(f"[Commander] Failed to connect to ExecutionMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to ExecutionMini: {str(e)}",
            "execution_mini_url": EXECUTION_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error in exec run: {e}")
        return {
            "status": "error",
            "message": str(e),
            "execution_mini_url": EXECUTION_MINI_URL
        }


@app.post("/commander/execute/speculative")
async def commander_execute_speculative(
    request: Dict[str, Any] = Body(..., description="Speculative実行リクエスト")
):
    """
    Speculative実行：軽量エンジンで複数候補を生成 → VerifierMiniで評価 → ベストを選択
    
    Request Body:
    {
        "payload": {
            "input": "...",
            "prompt": "..."
        },
        "draft_engine": "local",
        "n_candidates": 3,
        "quality_threshold": 70.0,
        "adaptive": true  # Commander経由はデフォルトTrue推奨
    }
    """
    try:
        # リクエストからパラメータを抽出
        payload = request.get("payload") or {
            "input": request.get("input"),
            "prompt": request.get("prompt", request.get("input")),
        }
        draft_engine = request.get("draft_engine", "local")
        n_candidates = int(request.get("n_candidates", 3))
        quality_threshold = float(request.get("quality_threshold", 70.0))
        adaptive = bool(request.get("adaptive", True))  # Commander経由はデフォルトTrue推奨
        api_key = request.get("api_key")
        
        resp = requests.post(
            f"{EXECUTION_MINI_URL}/execute/speculative",
            json=payload,
            params={
                "draft_engine": draft_engine,
                "n_candidates": n_candidates,
                "quality_threshold": quality_threshold,
                "adaptive": adaptive,
                "api_key": api_key
            },
            timeout=60 * n_candidates + 30  # 候補数に応じてタイムアウトを調整
        )
        resp.raise_for_status()
        data = resp.json()
        
        speculative_result = data.get("speculative", {})
        success = speculative_result.get("success", False)
        best = speculative_result.get("best", {})
        best_score = best.get("score", 0) if best else 0
        adaptive_info = speculative_result.get("adaptive_info", {})
        adaptive_level = adaptive_info.get("level", "unknown") if adaptive_info else None
        
        if success:
            logger.info(
                f"[Commander] Speculative execute succeeded: "
                f"engine={draft_engine}, candidates={n_candidates}, best_score={best_score:.2f}, "
                f"adaptive={adaptive}, level={adaptive_level}"
            )
        else:
            logger.warning(
                f"[Commander] Speculative execute failed: "
                f"engine={draft_engine}, candidates={n_candidates}, best_score={best_score:.2f}, "
                f"adaptive={adaptive}, level={adaptive_level}"
            )
        
        # ReasoningLogMiniに思考トレースを記録
        log_reasoning(
            mini_name="ExecutionMini",
            task="speculative_execute",
            input_data={
                "input": payload.get("input", "")[:200] if isinstance(payload.get("input"), str) else payload.get("input"),
                "draft_engine": draft_engine,
                "n_candidates": n_candidates,
                "quality_threshold": quality_threshold,
                "adaptive": adaptive
            },
            result={
                "status": "success" if success else "failure",
                "decision": "speculative_execute_completed",
                "best_score": best_score,
                "success": success,
                "candidates_count": len(speculative_result.get("candidates", []))
            },
            context={
                "draft_engine": draft_engine,
                "n_candidates": n_candidates,
                "quality_threshold": quality_threshold,
                "adaptive": adaptive,
                "adaptive_level": adaptive_level,
                "adaptive_info": adaptive_info,
                "nano_cpu": adaptive_info.get("nano", {}).get("cpu") if adaptive_info else None,
                "nano_memory": adaptive_info.get("nano", {}).get("memory") if adaptive_info else None,
                "nano_latency": adaptive_info.get("nano", {}).get("latency") if adaptive_info else None,
                "timestamp": datetime.now().isoformat(timespec="seconds")
            }
        )
        
        return {
            "status": "ok",
            "speculative": speculative_result,
            "execution_mini_url": EXECUTION_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to ExecutionMini (speculative): {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to ExecutionMini: {str(e)}",
            "execution_mini_url": EXECUTION_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error in speculative execute: {e}")
        return {
            "status": "error",
            "message": str(e),
            "execution_mini_url": EXECUTION_MINI_URL
        }


@app.get("/commander/exec/statistics")
async def exec_statistics():
    """ExecutionMiniの実行統計を取得"""
    try:
        resp = requests.get(f"{EXECUTION_MINI_URL}/statistics", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        return {
            "status": "ok",
            "exec_statistics": data.get("statistics", {}),
            "execution_mini_url": EXECUTION_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to ExecutionMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to ExecutionMini: {str(e)}",
            "execution_mini_url": EXECUTION_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting exec statistics: {e}")
        return {
            "status": "error",
            "message": str(e),
            "execution_mini_url": EXECUTION_MINI_URL
        }


@app.post("/commander/verify")
async def commander_verify(
    content: str = Body(..., description="評価するコンテンツ"),
    source: str = Body("execution_mini", description="入力元（Mini名など）"),
    quality_threshold: float = Body(70.0, description="品質スコアの閾値")
):
    """VerifierMini経由でコンテンツを検証"""
    try:
        resp = requests.post(
            f"{VERIFIER_MINI_URL}/verify",
            json={
                "content": content,
                "source": source,
                "quality_threshold": quality_threshold
            },
            timeout=15
        )
        resp.raise_for_status()
        data = resp.json()
        
        verification = data.get("verification", {})
        passed = verification.get("passed", False)
        
        if not passed:
            logger.warning(
                f"[Commander] VerifierMini verification failed: "
                f"safe={verification.get('safe')}, quality={verification.get('quality_score')}"
            )
        
        return {
            "status": "ok",
            "verifier_result": data,
            "verifier_mini_url": VERIFIER_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to VerifierMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to VerifierMini: {str(e)}",
            "verifier_mini_url": VERIFIER_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error in verify: {e}")
        return {
            "status": "error",
            "message": str(e),
            "verifier_mini_url": VERIFIER_MINI_URL
        }


@app.get("/commander/verify/statistics")
async def verifier_statistics():
    """VerifierMiniの検証統計を取得"""
    try:
        resp = requests.get(f"{VERIFIER_MINI_URL}/statistics", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        return {
            "status": "ok",
            "verifier_statistics": data.get("statistics", {}),
            "verifier_mini_url": VERIFIER_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to VerifierMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to VerifierMini: {str(e)}",
            "verifier_mini_url": VERIFIER_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting verifier statistics: {e}")
        return {
            "status": "error",
            "message": str(e),
            "verifier_mini_url": VERIFIER_MINI_URL
        }


@app.post("/commander/github/create_repo")
async def commander_github_create_repo(
    name: str = Body(..., description="GitHub リポジトリ名"),
    description: str = Body("", description="リポジトリの説明"),
    private: bool = Body(False, description="プライベートリポジトリにするかどうか"),
    auto_init: bool = Body(False, description="GitHub 側での auto_init を使うかどうか"),
):
    """
    GitHubMini の /github/create_repo をそのまま呼び出す薄いラッパー。
    """
    try:
        resp = requests.post(
            f"{GITHUB_MINI_URL}/github/create_repo",
            json={
                "name": name,
                "description": description,
                "private": private,
                "auto_init": auto_init,
            },
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to call GitHubMini /github/create_repo: {e}")
        return {
            "status": "error",
            "stage": "create_repo",
            "message": f"Failed to call GitHubMini /github/create_repo: {str(e)}",
            "github_mini_url": GITHUB_MINI_URL,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in commander_github_create_repo: {e}")
        return {
            "status": "error",
            "stage": "create_repo",
            "message": str(e),
            "github_mini_url": GITHUB_MINI_URL,
        }


@app.post("/commander/github/push_local")
async def commander_github_push_local(
    project_path: str = Body(..., description="ローカルプロジェクトのパス"),
    repo_url: str = Body(..., description="push 先の GitHub リポジトリ URL"),
    default_branch: str = Body("main", description="デフォルトブランチ名"),
    commit_message: str = Body("Initial commit", description="コミットメッセージ"),
):
    """
    GitHubMini の /github/push_local をそのまま呼び出す薄いラッパー。
    """
    try:
        resp = requests.post(
            f"{GITHUB_MINI_URL}/github/push_local",
            json={
                "project_path": project_path,
                "repo_url": repo_url,
                "default_branch": default_branch,
                "commit_message": commit_message,
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to call GitHubMini /github/push_local: {e}")
        return {
            "status": "error",
            "stage": "push_local",
            "message": f"Failed to call GitHubMini /github/push_local: {str(e)}",
            "github_mini_url": GITHUB_MINI_URL,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in commander_github_push_local: {e}")
        return {
            "status": "error",
            "stage": "push_local",
            "message": str(e),
            "github_mini_url": GITHUB_MINI_URL,
        }


@app.post("/commander/github/setup_actions")
async def commander_github_setup_actions(
    project_path: str = Body(..., description="ローカルプロジェクトのパス"),
    workflow_filename: str = Body("ci.yml", description="workflow ファイル名"),
    python_version: str = Body("3.11", description="CI で使用する Python バージョン"),
):
    """
    GitHubMini の /github/setup_actions をそのまま呼び出す薄いラッパー。
    """
    try:
        resp = requests.post(
            f"{GITHUB_MINI_URL}/github/setup_actions",
            json={
                "project_path": project_path,
                "workflow_filename": workflow_filename,
                "python_version": python_version,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to call GitHubMini /github/setup_actions: {e}")
        return {
            "status": "error",
            "stage": "setup_actions",
            "message": f"Failed to call GitHubMini /github/setup_actions: {str(e)}",
            "github_mini_url": GITHUB_MINI_URL,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in commander_github_setup_actions: {e}")
        return {
            "status": "error",
            "stage": "setup_actions",
            "message": str(e),
            "github_mini_url": GITHUB_MINI_URL,
        }


@app.post("/commander/github/create_branch")
async def commander_github_create_branch(
    repo_full: str = Body(..., description="owner/repo 形式のフルリポジトリ名"),
    branch: str = Body(..., description="作成するブランチ名"),
    base_branch: str = Body("main", description="ベースとするブランチ名"),
):
    """
    GitHubMini の /github/create_branch をそのまま呼び出す薄いラッパー。
    """
    try:
        resp = requests.post(
            f"{GITHUB_MINI_URL}/github/create_branch",
            json={
                "repo_full": repo_full,
                "branch": branch,
                "base_branch": base_branch,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to call GitHubMini /github/create_branch: {e}")
        return {
            "status": "error",
            "stage": "create_branch",
            "message": f"Failed to call GitHubMini /github/create_branch: {str(e)}",
            "github_mini_url": GITHUB_MINI_URL,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in commander_github_create_branch: {e}")
        return {
            "status": "error",
            "stage": "create_branch",
            "message": str(e),
            "github_mini_url": GITHUB_MINI_URL,
        }


@app.post("/commander/github/create_issue")
async def commander_github_create_issue(
    repo_full: str = Body(..., description="owner/repo 形式のフルリポジトリ名"),
    title: str = Body(..., description="Issue タイトル"),
    body: str = Body("", description="Issue 本文"),
    labels: Optional[list[str]] = Body(None, description="ラベル名のリスト"),
    assignees: Optional[list[str]] = Body(None, description="担当者の GitHub ユーザー名リスト"),
):
    """
    GitHubMini の /github/create_issue をそのまま呼び出す薄いラッパー。
    """
    try:
        resp = requests.post(
            f"{GITHUB_MINI_URL}/github/create_issue",
            json={
                "repo_full": repo_full,
                "title": title,
                "body": body,
                "labels": labels,
                "assignees": assignees,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to call GitHubMini /github/create_issue: {e}")
        return {
            "status": "error",
            "stage": "create_issue",
            "message": f"Failed to call GitHubMini /github/create_issue: {str(e)}",
            "github_mini_url": GITHUB_MINI_URL,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in commander_github_create_issue: {e}")
        return {
            "status": "error",
            "stage": "create_issue",
            "message": str(e),
            "github_mini_url": GITHUB_MINI_URL,
        }


@app.post("/commander/github/create_release")
async def commander_github_create_release(
    repo_full: str = Body(..., description="owner/repo 形式のフルリポジトリ名"),
    tag: str = Body(..., description="タグ名 (例: v0.1.0)"),
    name: str = Body(..., description="Release 表示名"),
    body: str = Body("", description="Release ノート"),
    draft: bool = Body(False, description="draft フラグ"),
    prerelease: bool = Body(False, description="pre-release フラグ"),
):
    """
    GitHubMini の /github/create_release をそのまま呼び出す薄いラッパー。
    """
    try:
        resp = requests.post(
            f"{GITHUB_MINI_URL}/github/create_release",
            json={
                "repo_full": repo_full,
                "tag": tag,
                "name": name,
                "body": body,
                "draft": draft,
                "prerelease": prerelease,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to call GitHubMini /github/create_release: {e}")
        return {
            "status": "error",
            "stage": "create_release",
            "message": f"Failed to call GitHubMini /github/create_release: {str(e)}",
            "github_mini_url": GITHUB_MINI_URL,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in commander_github_create_release: {e}")
        return {
            "status": "error",
            "stage": "create_release",
            "message": str(e),
            "github_mini_url": GITHUB_MINI_URL,
        }


@app.post("/commander/github/create_pull_request")
async def commander_github_create_pull_request(
    repo_full: str = Body(..., description="owner/repo 形式のフルリポジトリ名"),
    title: str = Body(..., description="PR タイトル"),
    body: str = Body("", description="PR 本文"),
    head: str = Body(..., description="head ブランチ名（例: feature/x）"),
    base: str = Body("main", description="マージ先ブランチ名"),
    draft: bool = Body(False, description="Draft PR として作成するかどうか"),
):
    """
    GitHubMini の /github/create_pull_request をそのまま呼び出す薄いラッパー。
    """
    try:
        resp = requests.post(
            f"{GITHUB_MINI_URL}/github/create_pull_request",
            json={
                "repo_full": repo_full,
                "title": title,
                "body": body,
                "head": head,
                "base": base,
                "draft": draft,
            },
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to call GitHubMini /github/create_pull_request: {e}")
        return {
            "status": "error",
            "stage": "create_pull_request",
            "message": f"Failed to call GitHubMini /github/create_pull_request: {str(e)}",
            "github_mini_url": GITHUB_MINI_URL,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in commander_github_create_pull_request: {e}")
        return {
            "status": "error",
            "stage": "create_pull_request",
            "message": str(e),
            "github_mini_url": GITHUB_MINI_URL,
        }


@app.post("/commander/github/start_feature")
async def commander_github_start_feature(
    payload: Dict[str, Any] = Body(
        ...,
        description=(
            "合成タスク: feature ブランチ作成 + Issue 作成\n"
            "必須: repo_full, feature_name\n"
            "任意: base_branch, branch, title, body, labels"
        ),
    )
):
    """
    合成タスク:
      1) feature ブランチ作成
      2) Issue 作成
    """
    try:
        repo_full = payload.get("repo_full")
        feature_name = payload.get("feature_name")
        if not repo_full or not feature_name:
            return {
                "status": "error",
                "stage": "commander.github.start_feature",
                "message": "repo_full と feature_name は必須です。",
            }

        base_branch = payload.get("base_branch", "main")
        branch = payload.get("branch") or f"feature/{feature_name}"
        title = payload.get("title") or f"[feature] {feature_name}"
        body = payload.get("body") or ""
        labels = payload.get("labels")

        # 1) ブランチ作成
        branch_req = {
            "repo_full": repo_full,
            "branch": branch,
            "base_branch": base_branch,
        }
        b_resp = requests.post(
            f"{GITHUB_MINI_URL}/github/create_branch",
            json=branch_req,
            timeout=60,
        )
        b_resp.raise_for_status()
        branch_json = b_resp.json()

        # 2) Issue 作成
        issue_req: Dict[str, Any] = {
            "repo_full": repo_full,
            "title": title,
            "body": body,
        }
        if labels is not None:
            issue_req["labels"] = labels

        i_resp = requests.post(
            f"{GITHUB_MINI_URL}/github/create_issue",
            json=issue_req,
            timeout=60,
        )
        i_resp.raise_for_status()
        issue_json = i_resp.json()

        return {
            "status": "ok",
            "stage": "commander.github.start_feature",
            "branch_name": branch,
            "branch": branch_json,
            "issue": issue_json,
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to call GitHubMini in start_feature: {e}")
        return {
            "status": "error",
            "stage": "commander.github.start_feature",
            "message": f"Failed to call GitHubMini: {e}",
            "github_mini_url": GITHUB_MINI_URL,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in commander_github_start_feature: {e}")
        return {
            "status": "error",
            "stage": "commander.github.start_feature",
            "message": str(e),
        }


@app.post("/commander/github/publish")
async def commander_github_publish(
    project_path: str = Body(..., description="ローカルプロジェクトのパス"),
    repo_name: str = Body(..., description="作成する GitHub リポジトリ名"),
    description: str = Body("", description="リポジトリの説明"),
    private: bool = Body(False, description="プライベートリポジトリにするかどうか"),
    default_branch: str = Body("main", description="デフォルトブランチ名"),
    commit_message: str = Body("Initial commit from GitHubMini", description="初回コミットメッセージ"),
    setup_actions: bool = Body(True, description="CI Workflow を自動生成するかどうか"),
    python_version: str = Body("3.11", description="CI で使用する Python バージョン"),
):
    """
    GitHubMini 経由で
    1) GitHub リポジトリ作成
    2) （オプション）CI Workflow 生成
    3) ローカルプロジェクトを initial commit & push
    までをワンショットで実行する。
    """
    try:
        # 1) Token セット済みか確認
        try:
            token_resp = requests.get(f"{GITHUB_MINI_URL}/github/check_token", timeout=10)
            token_resp.raise_for_status()
            token_data = token_resp.json()
            if not token_data.get("has_token"):
                return {
                    "status": "error",
                    "stage": "check_token",
                    "message": "GitHubMini にトークンが設定されていません（/github/set_token を先に実行してください）。",
                    "github_mini_url": GITHUB_MINI_URL,
                }
        except requests.exceptions.RequestException as e:
            logger.warning(f"[Commander] Failed to connect to GitHubMini (check_token): {e}")
            return {
                "status": "error",
                "stage": "check_token",
                "message": f"GitHubMini への接続に失敗しました: {str(e)}",
                "github_mini_url": GITHUB_MINI_URL,
            }

        # 2) リポジトリ作成
        try:
            create_resp = requests.post(
                f"{GITHUB_MINI_URL}/github/create_repo",
                json={
                    "name": repo_name,
                    "description": description,
                    "private": private,
                    "auto_init": False,
                },
                timeout=30,
            )
            create_resp.raise_for_status()
            create_data = create_resp.json()
        except requests.exceptions.RequestException as e:
            logger.warning(f"[Commander] Failed to create repo via GitHubMini: {e}")
            return {
                "status": "error",
                "stage": "create_repo",
                "message": f"GitHubMini 経由でのリポジトリ作成に失敗しました: {str(e)}",
                "github_mini_url": GITHUB_MINI_URL,
            }

        clone_url = create_data.get("clone_url")
        if not clone_url:
            raise RuntimeError("GitHubMini /github/create_repo の応答に clone_url が含まれていません。")

        workflow_path: str | None = None

        # 3) CI Workflow 生成（オプション）
        if setup_actions:
            try:
                wf_resp = requests.post(
                    f"{GITHUB_MINI_URL}/github/setup_actions",
                    json={
                        "project_path": project_path,
                        "workflow_filename": "ci.yml",
                        "python_version": python_version,
                    },
                    timeout=30,
                )
                wf_resp.raise_for_status()
                wf_data = wf_resp.json()
                workflow_path = wf_data.get("workflow_path")
            except requests.exceptions.RequestException as e:
                logger.warning(f"[Commander] Failed to setup actions via GitHubMini: {e}")
                return {
                    "status": "error",
                    "stage": "setup_actions",
                    "message": f"GitHubMini 経由での CI Workflow 生成に失敗しました: {str(e)}",
                    "github_mini_url": GITHUB_MINI_URL,
                }

        # 4) ローカルプロジェクトを push
        try:
            push_resp = requests.post(
                f"{GITHUB_MINI_URL}/github/push_local",
                json={
                    "project_path": project_path,
                    "repo_url": clone_url,
                    "default_branch": default_branch,
                    "commit_message": commit_message,
                },
                timeout=120,
            )
            push_resp.raise_for_status()
            push_data = push_resp.json()
        except requests.exceptions.RequestException as e:
            logger.warning(f"[Commander] Failed to push local via GitHubMini: {e}")
            return {
                "status": "error",
                "stage": "push_local",
                "message": f"GitHubMini 経由での push に失敗しました: {str(e)}",
                "github_mini_url": GITHUB_MINI_URL,
            }

        return {
            "status": "ok",
            "stage": "completed",
            "github_mini_url": GITHUB_MINI_URL,
            "repo": create_data,
            "push": push_data,
            "workflow_path": workflow_path,
        }
    except Exception as e:
        logger.error(f"[Commander] Error in github_publish: {e}")
        return {
            "status": "error",
            "stage": "unknown",
            "message": str(e),
            "github_mini_url": GITHUB_MINI_URL,
        }


@app.post("/commander/reflect")
async def commander_reflect(
    prompt: str = Body(..., description="推論プロンプト"),
    engine: str = Body("local", description="エンジン名（local, gpt, gemini, claude）"),
    max_retries: int = Body(2, description="最大再試行回数"),
    quality_threshold: float = Body(70.0, description="品質スコアの閾値"),
    api_key: Optional[str] = Body(None, description="APIキー（必要に応じて）")
):
    """ReflectMini経由で再試行・改善サイクルを実行"""
    try:
        resp = requests.post(
            f"{REFLECT_MINI_URL}/reflect",
            json={
                "prompt": prompt,
                "engine": engine,
                "max_retries": max_retries,
                "quality_threshold": quality_threshold,
                "api_key": api_key
            },
            timeout=120
        )
        resp.raise_for_status()
        data = resp.json()
        
        reflection = data.get("reflection", {})
        success = reflection.get("success", False)
        
        if success:
            logger.info(
                f"[Commander] ReflectMini succeeded: "
                f"engine={engine}, attempts={len(reflection.get('attempts', []))}"
            )
        else:
            logger.warning(
                f"[Commander] ReflectMini failed after {max_retries} attempts: "
                f"engine={engine}, best_score={reflection.get('best_score', 0)}"
            )
        
        return {
            "status": "ok",
            "reflection": reflection,
            "reflect_mini_url": REFLECT_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to ReflectMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to ReflectMini: {str(e)}",
            "reflect_mini_url": REFLECT_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error in reflect: {e}")
        return {
            "status": "error",
            "message": str(e),
            "reflect_mini_url": REFLECT_MINI_URL
        }


@app.get("/commander/reflect/statistics")
async def reflect_statistics():
    """ReflectMiniの改善統計を取得"""
    try:
        resp = requests.get(f"{REFLECT_MINI_URL}/statistics", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        return {
            "status": "ok",
            "reflect_statistics": data.get("statistics", {}),
            "reflect_mini_url": REFLECT_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to ReflectMini: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to ReflectMini: {str(e)}",
            "reflect_mini_url": REFLECT_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting reflect statistics: {e}")
        return {
            "status": "error",
            "message": str(e),
            "reflect_mini_url": REFLECT_MINI_URL
        }


@app.post("/commander/reflect/external")
async def commander_reflect_external(
    prompt: str = Body(..., description="推論プロンプト"),
    engine: str = Body("local", description="コード生成に使うエンジン"),
    max_retries: int = Body(2, ge=1, le=5, description="最大再試行回数"),
    quality_threshold: float = Body(70.0, ge=0.0, le=100.0, description="品質スコアの閾値"),
    api_key: Optional[str] = Body(None, description="APIキー（必要に応じて）"),
    timeout: int = Body(10, ge=1, le=60, description="コード実行タイムアウト（秒）")
):
    """外部推論版 ARC を ReflectMini 経由で実行"""
    try:
        resp = requests.post(
            f"{REFLECT_MINI_URL}/reflect/external",
            json={
                "prompt": prompt,
                "engine": engine,
                "max_retries": max_retries,
                "quality_threshold": quality_threshold,
                "api_key": api_key,
                "timeout": timeout
            },
            timeout=timeout * max_retries + 120
        )
        resp.raise_for_status()
        data = resp.json()
        reflection = data.get("reflection", {})
        success = reflection.get("success", False)
        
        if success:
            logger.info(
                f"[Commander] External Reflect succeeded: "
                f"engine={engine}, attempts={len(reflection.get('attempts', []))}"
            )
        else:
            logger.warning(
                f"[Commander] External Reflect failed after {max_retries} attempts: "
                f"engine={engine}, best_score={reflection.get('best_score', 0)}"
            )
        
        return {
            "status": "ok",
            "reflection": reflection,
            "reflect_mini_url": REFLECT_MINI_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to ReflectMini (external): {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to ReflectMini: {str(e)}",
            "reflect_mini_url": REFLECT_MINI_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error in external reflect: {e}")
        return {
            "status": "error",
            "message": str(e),
            "reflect_mini_url": REFLECT_MINI_URL
        }


@app.get("/commander/nano/status")
async def nano_status():
    """NanoCoreの監視ステータスを取得"""
    try:
        resp = requests.get(f"{NANO_CORE_URL}/status", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        return {
            "status": "ok",
            "nano_status": data,
            "nano_core_url": NANO_CORE_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to NanoCore: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to NanoCore: {str(e)}",
            "nano_core_url": NANO_CORE_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error getting nano status: {e}")
        return {
            "status": "error",
            "message": str(e),
            "nano_core_url": NANO_CORE_URL
        }


@app.post("/commander/micro/repair")
async def trigger_repair(repair_data: Dict[str, Any] = Body(...)):
    """MicroCore経由で修復をトリガー"""
    try:
        resp = requests.post(
            f"{MICRO_CORE_URL}/repair",
            json=repair_data,
            timeout=30
        )
        resp.raise_for_status()
        data = resp.json()
        
        mini_name = repair_data.get("mini", "unknown")
        port = repair_data.get("port", 0)
        action = data.get("action", "unknown")
        
        logger.info(
            f"[Commander] MicroCore repair triggered: "
            f"mini={mini_name}, port={port}, action={action}"
        )
        
        return {
            "status": "ok",
            "repair_result": data,
            "micro_core_url": MICRO_CORE_URL
        }
    except requests.exceptions.RequestException as e:
        logger.warning(f"[Commander] Failed to connect to MicroCore: {e}")
        return {
            "status": "error",
            "message": f"Failed to connect to MicroCore: {str(e)}",
            "micro_core_url": MICRO_CORE_URL
        }
    except Exception as e:
        logger.error(f"[Commander] Error triggering repair: {e}")
        return {
            "status": "error",
            "message": str(e),
            "micro_core_url": MICRO_CORE_URL
        }


@app.post("/commander/log/repair")
async def log_repair(repair_data: Dict[str, Any] = Body(...)):
    """修復ログを受け取る（MicroCoreからの通知用）"""
    try:
        mini_name = repair_data.get("mini", "unknown")
        port = repair_data.get("port", 0)
        action = repair_data.get("action", "unknown")
        
        logger.info(
            f"[Commander] Repair logged: "
            f"mini={mini_name}, port={port}, action={action}"
        )
        
        return {
            "status": "ok",
            "message": "Repair log recorded"
        }
    except Exception as e:
        logger.error(f"[Commander] Error logging repair: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/api/minis/list")
async def api_minis_list():
    """
    Hub APIの/api/minis/listをプロキシするエンドポイント（ID情報も含む）
    
    Commander経由でHub APIのMini一覧を取得し、ID情報を追加する
    """
    try:
        # commander_config.jsonからID情報を読み込む
        id_mapping = _load_mini_id_mapping()
        
        resp = requests.get(f"{HUB_API_URL}/api/minis/list", timeout=5)
        resp.raise_for_status()
        data = resp.json()
        
        # ID情報を追加
        if data.get("status") == "ok" and "minis" in data:
            minis_dict = data.get("minis", {})
            for mini_id, mini_info in minis_dict.items():
                if isinstance(mini_info, dict):
                    port = mini_info.get("port", 0)
                    id_info = id_mapping.get(str(port)) or id_mapping.get(mini_id) or {}
                    mini_info["service_type"] = id_info.get("service_type")
                    mini_info["instance_id"] = id_info.get("instance_id")
        
        return data
    except requests.exceptions.RequestException as e:
        logger.error(f"[Commander] Failed to proxy /api/minis/list to Hub: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/api/minis/status")
async def api_minis_status():
    """
    Miniステータスを取得（ID情報も含む）
    
    Hub APIと統合して、全Miniの状態を返す
    """
    try:
        return get_minis_status()
    except Exception as e:
        logger.error(f"[Commander] Failed to get minis status: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/api/minis/{mini_name}/restart")
async def api_mini_restart(mini_name: str):
    """
    Miniを再起動
    
    Parameters
    ----------
    mini_name : str
        Mini名（例: "ClarifyMini"）
    """
    try:
        import subprocess
        import platform
        from pathlib import Path
        
        # commander_config.jsonからMini情報を取得
        config_path = BASE / "configs" / "commander_config.json"
        if not config_path.exists():
            return {"status": "error", "message": "commander_config.json not found"}
        
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        if mini_name not in config:
            return {"status": "error", "message": f"Mini '{mini_name}' not found in config"}
        
        mini_config = config[mini_name]
        port = mini_config.get("port")
        module_path = None
        
        # launch_all.pyのロジックを参考にモジュールパスを決定
        mini_key = mini_name.lower().replace("mini", "").replace("_", "")
        if mini_name == "RecoveryAnalyzerMini":
            module_path = "no_stall.minis.recovery_analyzer_mini.service"
        elif mini_name == "MetaAutohealOptimizerMini":
            module_path = "no_stall.minis.meta_autoheal_optimizer.service"
        elif mini_name == "NetworkWatchMini":
            module_path = "no_stall.minis.network_watch_mini.service"
        elif mini_name == "PortwatchMini":
            module_path = "no_stall.minis.port_watch_mini.service"
        elif mini_name == "GithubMini":
            module_path = "no_stall.minis.github_mini.service"
        elif mini_name == "RulesmanagerMini":
            module_path = "no_stall.minis.rules_manager_mini"
        else:
            module_path = f"no_stall.minis.{mini_key}_mini.service"
        
        # 既存プロセスを終了（ポートで検索）
        if port:
            try:
                import psutil
                for proc in psutil.process_iter(['pid', 'name', 'connections']):
                    try:
                        conns = proc.info.get('connections')
                        if conns:
                            for conn in conns:
                                if conn.laddr.port == port:
                                    proc.kill()
                                    logger.info(f"[Commander] Killed process on port {port}")
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            except Exception as e:
                logger.warning(f"[Commander] Failed to kill existing process: {e}")
        
        # Miniを起動
        if mini_name == "RulesmanagerMini" or "rules_manager" in module_path.lower():
            cmd = [sys.executable, "-m", module_path]
        else:
            cmd = [
                sys.executable,
                "-m", "uvicorn",
                f"{module_path}:app",
                "--host", "127.0.0.1",
                "--port", str(port),
                "--log-level", "warning"
            ]
        
        creation_flags = 0
        if platform.system() == "Windows":
            creation_flags = subprocess.CREATE_NO_WINDOW
        
        proc = subprocess.Popen(
            cmd,
            cwd=str(BASE),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags
        )
        
        logger.info(f"[Commander] Restarted Mini: {mini_name} (PID: {proc.pid})")
        
        return {
            "status": "ok",
            "message": f"Mini '{mini_name}' restarted",
            "pid": proc.pid,
            "port": port
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to restart Mini '{mini_name}': {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/api/system/restart_all")
async def api_restart_all():
    """
    全Miniを再起動（BootFlowMini経由）
    """
    try:
        # BootFlowMiniのrestart_failedエンドポイントを呼び出す
        boot_flow_url = os.getenv("BOOT_FLOW_URL", "http://127.0.0.1:8500")
        resp = requests.get(f"{boot_flow_url}/restart_failed", timeout=30)
        resp.raise_for_status()
        data = resp.json()
        
        logger.info(f"[Commander] Restarted all minis: {data.get('success_count', 0)}/{data.get('total_count', 0)}")
        
        return {
            "status": "ok",
            "message": "All minis restarted",
            "boot_flow": data
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to restart all minis: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/api/minis/{mini_name}/config")
async def api_mini_config(mini_name: str):
    """
    Miniの設定情報を取得
    
    Parameters
    ----------
    mini_name : str
        Mini名
    """
    try:
        # commander_config.jsonから取得
        config_path = BASE / "configs" / "commander_config.json"
        if not config_path.exists():
            return {"status": "error", "message": "commander_config.json not found"}
        
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        if mini_name not in config:
            return {"status": "error", "message": f"Mini '{mini_name}' not found"}
        
        mini_config = config[mini_name]
        
        # service_info.jsonも取得
        mini_key = mini_name.lower().replace("mini", "").replace("_", "")
        service_info_path = BASE / "no_stall" / "minis" / f"{mini_key}_mini" / "service_info.json"
        service_info = {}
        if service_info_path.exists():
            with open(service_info_path, "r", encoding="utf-8") as f:
                service_info = json.load(f)
        
        return {
            "status": "ok",
            "commander_config": mini_config,
            "service_info": service_info
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to get Mini config: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/api/minis/elo")
async def api_minis_elo():
    """
    ELOレーティング一覧を取得（ID情報も含む）
    """
    try:
        # Hub APIからELOデータを取得
        resp = requests.get(f"{HUB_API_URL}/api/minis/elo", timeout=5)
        if resp.status_code == 200:
            hub_data = resp.json()
            elo_ratings = hub_data.get("elo_ratings", {})
        else:
            elo_ratings = {}
        
        # commander_config.jsonからID情報を取得
        config_path = BASE / "configs" / "commander_config.json"
        id_mapping = {}
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                for mini_name, mini_config in config.items():
                    port = mini_config.get("port")
                    service_type = mini_config.get("service_type")
                    instance_id = mini_config.get("instance_id")
                    if port:
                        id_mapping[str(port)] = {
                            "service_type": service_type,
                            "instance_id": instance_id,
                            "mini_name": mini_name
                        }
        
        # ELOデータにID情報を追加
        elo_with_ids = []
        for mini_id, elo_rating in elo_ratings.items():
            # mini_idからportを推測（例: "clarify_mini_001" -> port 8301）
            port = None
            for p, info in id_mapping.items():
                if info["mini_name"].lower().replace("mini", "") in mini_id.lower():
                    port = p
                    break
            
            id_info = id_mapping.get(str(port)) or {}
            
            elo_with_ids.append({
                "mini_id": mini_id,
                "elo_rating": elo_rating,
                "service_type": id_info.get("service_type"),
                "instance_id": id_info.get("instance_id"),
                "mini_name": id_info.get("mini_name"),
                "port": port
            })
        
        # Service Typeでグループ化
        by_service_type = {}
        for elo_data in elo_with_ids:
            service_type = elo_data.get("service_type", "unknown")
            if service_type not in by_service_type:
                by_service_type[service_type] = []
            by_service_type[service_type].append(elo_data)
        
        return {
            "status": "ok",
            "elo_ratings": elo_ratings,
            "elo_with_ids": elo_with_ids,
            "by_service_type": by_service_type,
            "total": len(elo_ratings)
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to get ELO ratings: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/api/minis/factory/generate")
async def api_mini_factory_generate(
    template_mini_name: str,
    new_mini_name: Optional[str] = None,
    service_type: Optional[str] = None
):
    """
    Mini Factory: Miniを生成
    
    Parameters
    ----------
    template_mini_name : str
        テンプレートMini名（例: "ClarifyMini"）
    new_mini_name : str, optional
        新しいMini名（指定しない場合は自動生成）
    service_type : str, optional
        Service Type（指定しない場合はテンプレートから継承）
    
    Returns
    -------
    Dict[str, Any]
        生成結果
    """
    try:
        from no_stall.mini_factory import MiniFactory
        
        factory = MiniFactory(BASE)
        result = factory.generate_mini(
            template_mini_name=template_mini_name,
            new_mini_name=new_mini_name,
            service_type=service_type
        )
        
        if result.get("status") == "ok":
            logger.info(f"[Commander] Mini Factory: Generated '{result.get('mini_name')}'")
        
        return result
    except Exception as e:
        logger.error(f"[Commander] Mini Factory error: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/api/minis/factory/generate_from_elo")
async def api_mini_factory_generate_from_elo(service_type: str):
    """
    Mini Factory: ELOデータを基にMiniを生成
    
    Parameters
    ----------
    service_type : str
        Service Type（例: "S-0101"）
    
    Returns
    -------
    Dict[str, Any]
        生成結果
    """
    try:
        from no_stall.mini_factory import MiniFactory
        
        factory = MiniFactory(BASE)
        result = factory.generate_from_elo(service_type, f"http://127.0.0.1:{COMMANDER_PORT}")
        
        if result.get("status") == "ok":
            logger.info(f"[Commander] Mini Factory: Generated from ELO '{result.get('mini_name')}'")
        
        return result
    except Exception as e:
        logger.error(f"[Commander] Mini Factory error: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/api/answer_pool/statistics")
async def api_answer_pool_statistics():
    """
    Answer Poolの統計情報を取得
    """
    try:
        if not ANSWER_POOL_AVAILABLE or not get_answer_pool:
            return {
                "status": "error",
                "message": "Answer Pool not available"
            }
        
        answer_pool = get_answer_pool()
        stats = answer_pool.get_statistics()
        
        return {
            "status": "ok",
            "statistics": stats
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to get Answer Pool statistics: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/api/answer_pool/pick_two")
async def api_answer_pool_pick_two(
    service_type: Optional[str] = Body(None),
    exclude_mini_ids: Optional[List[str]] = Body(None)
):
    """
    Answer Poolから2つの回答を選ぶ（Good Pattern重み付きランダム）
    
    Parameters
    ----------
    service_type : str, optional
        Service Typeでフィルタ
    exclude_mini_ids : List[str], optional
        除外するMini IDリスト
    
    Returns
    -------
    Dict[str, Any]
        選ばれた2つの回答
    """
    try:
        if not ANSWER_POOL_AVAILABLE or not get_answer_pool:
            return {
                "status": "error",
                "message": "Answer Pool not available"
            }
        
        # ELOレーティングを取得
        elo_ratings = {}
        try:
            elo_resp = requests.get(f"{HUB_API_URL}/api/minis/elo", timeout=2)
            if elo_resp.status_code == 200:
                elo_json = elo_resp.json()
                elo_ratings = elo_json.get("elo_ratings", {})
        except Exception:
            pass
        
        answer_pool = get_answer_pool(service_type)
        answer1, answer2 = answer_pool.pick_two(
            elo_ratings=elo_ratings,
            exclude_mini_ids=exclude_mini_ids
        )
        
        if answer1 is None or answer2 is None:
            return {
                "status": "error",
                "message": "Not enough answers in pool"
            }
        
        return {
            "status": "ok",
            "answer1": answer1,
            "answer2": answer2
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to pick two from Answer Pool: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/api/flux/integrate")
async def api_flux_integrate(
    answer1: Dict[str, Any] = Body(...),
    answer2: Dict[str, Any] = Body(...),
    original_context: Optional[Dict[str, Any]] = Body(None),
    task_type: Optional[str] = Body(None)
):
    """
    Flux Integration Coreで2つの回答を統合
    
    Parameters
    ----------
    answer1 : Dict[str, Any]
        1つ目の回答
    answer2 : Dict[str, Any]
        2つ目の回答
    original_context : Dict[str, Any], optional
        元のコンテキスト
    task_type : str, optional
        タスクタイプ
    
    Returns
    -------
    Dict[str, Any]
        統合されたコンテキスト
    """
    try:
        if not FLUX_INTEGRATION_AVAILABLE or not _flux_integration:
            return {
                "status": "error",
                "message": "Flux Integration Core not available"
            }
        
        integrated_context = _flux_integration.integrate_answers(
            answer1=answer1,
            answer2=answer2,
            original_context=original_context,
            task_type=task_type
        )
        
        return {
            "status": "ok",
            "integrated_context": integrated_context
        }
    except Exception as e:
        logger.error(f"[Commander] Flux integration failed: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/api/evolution/statistics")
async def api_evolution_statistics(window_generations: Optional[int] = None):
    """
    Evolution Log Centerの統計情報を取得
    
    Parameters
    ----------
    window_generations : int, optional
        集計対象の世代数
    
    Returns
    -------
    Dict[str, Any]
        統計情報
    """
    try:
        from .evolution_log_center import get_evolution_log_center
        log_center = get_evolution_log_center()
        stats = log_center.get_statistics(window_generations=window_generations)
        
        return {
            "status": "ok",
            "statistics": stats
        }
    except ImportError:
        return {
            "status": "error",
            "message": "Evolution Log Center not available"
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to get evolution statistics: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/api/evolution/events")
async def api_evolution_events(
    limit: Optional[int] = None,
    event_type: Optional[str] = None,
    generation_min: Optional[int] = None,
    generation_max: Optional[int] = None
):
    """
    Evolution Log Centerのイベントを取得
    
    Parameters
    ----------
    limit : int, optional
        最大取得数
    event_type : str, optional
        イベント種別でフィルタ
    generation_min : int, optional
        最小世代
    generation_max : int, optional
        最大世代
    
    Returns
    -------
    Dict[str, Any]
        イベントリスト
    """
    try:
        from .evolution_log_center import get_evolution_log_center
        log_center = get_evolution_log_center()
        events = log_center.load_events(
            limit=limit,
            event_type=event_type,
            generation_min=generation_min,
            generation_max=generation_max
        )
        
        return {
            "status": "ok",
            "events": events,
            "count": len(events)
        }
    except ImportError:
        return {
            "status": "error",
            "message": "Evolution Log Center not available"
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to get evolution events: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/api/answer_pool/integrate_and_route")
async def api_answer_pool_integrate_and_route(
    service_type: Optional[str] = Body(None),
    exclude_mini_ids: Optional[List[str]] = Body(None),
    original_context: Optional[Dict[str, Any]] = Body(None),
    task_type: Optional[str] = Body(None)
):
    """
    Answer Poolから2つを選び、Fluxで統合して次のMiniにルーティング
    
    Parameters
    ----------
    service_type : str, optional
        Service Typeでフィルタ
    exclude_mini_ids : List[str], optional
        除外するMini IDリスト
    original_context : Dict[str, Any], optional
        元のコンテキスト
    task_type : str, optional
        タスクタイプ
    
    Returns
    -------
    Dict[str, Any]
        統合されたコンテキストとルーティング情報
    """
    try:
        if not ANSWER_POOL_AVAILABLE or not get_answer_pool:
            return {
                "status": "error",
                "message": "Answer Pool not available"
            }
        
        if not FLUX_INTEGRATION_AVAILABLE or not _flux_integration:
            return {
                "status": "error",
                "message": "Flux Integration Core not available"
            }
        
        # ELOレーティングを取得
        elo_ratings = {}
        try:
            elo_resp = requests.get(f"{HUB_API_URL}/api/minis/elo", timeout=2)
            if elo_resp.status_code == 200:
                elo_json = elo_resp.json()
                elo_ratings = elo_json.get("elo_ratings", {})
        except Exception:
            pass
        
        # Answer Poolから2つを選ぶ
        answer_pool = get_answer_pool(service_type)
        answer1, answer2 = answer_pool.pick_two(
            elo_ratings=elo_ratings,
            exclude_mini_ids=exclude_mini_ids
        )
        
        if answer1 is None or answer2 is None:
            return {
                "status": "error",
                "message": "Not enough answers in pool"
            }
        
        # Fluxで統合
        integrated_context = _flux_integration.integrate_answers(
            answer1=answer1,
            answer2=answer2,
            original_context=original_context,
            task_type=task_type
        )
        
        logger.info(
            f"[Commander] Integrated answers from Answer Pool: "
            f"answer1={answer1.get('mini_id')}, answer2={answer2.get('mini_id')}, "
            f"key_points={len(integrated_context.get('key_points', []))}"
        )
        
        return {
            "status": "ok",
            "answer1": answer1,
            "answer2": answer2,
            "integrated_context": integrated_context
        }
    except Exception as e:
        logger.error(f"[Commander] Answer Pool integration and routing failed: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.get("/api/minis/synergy")
async def api_minis_synergy():
    """
    Synergyマップを取得（ID情報も含む）
    """
    try:
        # Hub APIからSynergyデータを取得
        resp = requests.get(f"{HUB_API_URL}/api/minis/synergy", timeout=5)
        if resp.status_code == 200:
            hub_data = resp.json()
            synergy_map = hub_data.get("synergy_map", {})
        else:
            synergy_map = {}
        
        # commander_config.jsonからID情報を取得
        config_path = BASE / "configs" / "commander_config.json"
        id_mapping = {}
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                for mini_name, mini_config in config.items():
                    port = mini_config.get("port")
                    service_type = mini_config.get("service_type")
                    instance_id = mini_config.get("instance_id")
                    if port:
                        id_mapping[str(port)] = {
                            "service_type": service_type,
                            "instance_id": instance_id,
                            "mini_name": mini_name
                        }
        
        # SynergyデータにID情報を追加
        synergy_with_ids = []
        for mini_a, mini_b_map in synergy_map.items():
            for mini_b, synergy_value in mini_b_map.items():
                # mini_idからportを推測
                port_a = None
                port_b = None
                for p, info in id_mapping.items():
                    if info["mini_name"].lower().replace("mini", "") in mini_a.lower():
                        port_a = p
                    if info["mini_name"].lower().replace("mini", "") in mini_b.lower():
                        port_b = p
                
                id_info_a = id_mapping.get(str(port_a)) or {}
                id_info_b = id_mapping.get(str(port_b)) or {}
                
                synergy_with_ids.append({
                    "mini_a": mini_a,
                    "mini_b": mini_b,
                    "synergy": synergy_value,
                    "service_type_a": id_info_a.get("service_type"),
                    "instance_id_a": id_info_a.get("instance_id"),
                    "mini_name_a": id_info_a.get("mini_name"),
                    "service_type_b": id_info_b.get("service_type"),
                    "instance_id_b": id_info_b.get("instance_id"),
                    "mini_name_b": id_info_b.get("mini_name"),
                })
        
        # Service Typeペアでグループ化
        by_service_pair = {}
        for synergy_data in synergy_with_ids:
            service_a = synergy_data.get("service_type_a", "unknown")
            service_b = synergy_data.get("service_type_b", "unknown")
            pair_key = f"{service_a} × {service_b}"
            if pair_key not in by_service_pair:
                by_service_pair[pair_key] = []
            by_service_pair[pair_key].append(synergy_data)
        
        return {
            "status": "ok",
            "synergy_map": synergy_map,
            "synergy_with_ids": synergy_with_ids,
            "by_service_pair": by_service_pair,
            "total_pairs": len(synergy_with_ids)
        }
    except Exception as e:
        logger.error(f"[Commander] Failed to get Synergy map: {e}")
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/commander/run")
async def commander_run(request: CommanderRunRequest) -> Dict[str, Any]:
    """
    Commander実行エンドポイント
    
    Clarify → Commit パイプラインを実行
    
    Parameters
    ----------
    request : CommanderRunRequest
        実行リクエスト
    
    Returns
    -------
    Dict[str, Any]
        実行結果
    """
    try:
        source = request.source or "direct"
        logger.info(f"[Commander] commander_run called: operation={request.operation}, text_length={len(request.text)}, source={source}")
        
        # -------------------------
        # Auto Depth Loop: 深度決定
        # -------------------------
        options = request.options or {}
        options.setdefault("meta", {})
        global_goal_value = request.global_goal
        goal = global_goal_value or "タスクの目的が未設定です"
        options["meta"]["global_goal"] = goal
        cursor_mini_result = invoke_cursor_context_mini(goal, request.text, request.operation)
        cursor_context_meta = extract_cursor_context(cursor_mini_result, global_goal_value)
        options["meta"]["cursor_context"] = cursor_context_meta
        
        # 深度コンテキスト組み立て（必要十分な軽さにしてある）
        ctx = None
        if DEPTH_POLICY_AVAILABLE and DepthContext is not None:
            ctx = DepthContext(
                operation=request.operation,
                # ここは必要に応じて LogCurator / HealthMini から値を引くように拡張してOK
                recent_error_rate=0.0,
                recent_latency_avg=0.0,
                shadow_queue_size=0,
            )
        
        # 既に depth 指定があればそれを優先
        if request.depth is not None:
            desired_depth = int(request.depth)
        elif DEPTH_POLICY_AVAILABLE and depth_policy is not None:
            desired_depth = depth_policy.estimate_depth(
                text=request.text,
                operation=request.operation,
                ctx=ctx
            )
        else:
            desired_depth = 2  # デフォルト
        
        # options に埋めて Mini に渡す
        options.setdefault("depth", desired_depth)
        options["meta"]["source"] = source
        
        logger.info(
            "[DepthPolicy] operation=%s text_len=%d depth=%d source=%s",
            request.operation,
            len(request.text or ""),
            desired_depth,
            source
        )
        
        # Shadow経由のリクエストをログに残す
        if source in ("shadow_proxy", "shadow_sync"):
            logger.info(f"[Commander] Request from Shadow Commander: source={source}")
            # Shadow同期の場合は進化判断の材料として記録
            if source == "shadow_sync":
                from cluster_manager.memory_manager import log_usage
                log_usage("shadow_sync", details={"operation": request.operation})
        
        # Auto Locate機能: ユーザーテキストから対象ファイルを自動解決
        target_file = None
        file_content = None
        if AUTO_LOCATE_AVAILABLE:
            try:
                target_file = resolve_target_file(request.operation, request.text)
                if target_file:
                    logger.info(f"[Commander] Auto-located target file: {target_file}")
                    file_content = get_file_content(str(target_file.name) if hasattr(target_file, 'name') else str(target_file))
                    if file_content:
                        logger.info(f"[Commander] Loaded file content ({len(file_content)} chars)")
            except Exception as e:
                logger.warning(f"[Commander] Auto locate failed: {e}")
        
        # ParallelDispatcherを一時的に無効化して、新しいInput Injectionパイプラインをテスト
        # ParallelDispatcherが利用可能で、operationがsummarize/translateの場合
        # ただし、候補が2つ以上ある場合のみ使用
        use_parallel = False  # 一時的に無効化
        logger.info(f"[Commander] use_parallel={use_parallel}, _parallel_dispatcher={_parallel_dispatcher is not None}")
        if (use_parallel and _parallel_dispatcher is not None and 
            request.operation in ["summarize", "translate"]):
            logger.info(f"[Commander] Checking ParallelDispatcher for operation: {request.operation}")
            
            # ParallelDispatcherを使用（候補が2つ以上ある場合のみ）
            try:
                status_data = get_minis_status()
                if status_data.get("status") != "ok":
                    raise HTTPException(status_code=503, detail="Failed to get minis status")
                
                minis = status_data.get("minis", [])
                commit_candidates = []
                
                for mini in minis:
                    abilities = mini.get("abilities", [])
                    status = mini.get("status", "unknown")
                    
                    # 汎用Mini × 状況依存の役割チェンジ（abilityフィルタリングを緩和）
                    # "commit"を持っている場合はボーナス、持っていなくても候補に含める
                    if status == "idle":
                        score = mini.get("score", 0.0)
                        load = mini.get("load", 0)
                        # abilityマッチングボーナス（必須条件ではない）
                        ability_bonus = 0.2 if "commit" in abilities else 0.0
                        commit_candidates.append((mini.get("mini_id"), mini, ability_bonus))
                
                if not commit_candidates:
                    raise HTTPException(status_code=503, detail="No Mini available (all minis are busy)")
                
                # abilityボーナスを考慮してソート
                commit_candidates.sort(key=lambda x: (-(x[1].get("score", 0.0) + x[2]), x[1].get("load", 0)))
                # ability_bonusを削除して元の形式に戻す
                commit_candidates = [(x[0], x[1]) for x in commit_candidates]
                
                # 候補が2つ以上ある場合のみParallelDispatcherを使用
                if len(commit_candidates) >= 2:
                    selected_candidates = commit_candidates[:2]  # 上位2つ
                    
                    logger.info(f"[Commander] Using ParallelDispatcher with {len(selected_candidates)} candidates")
                    result = _parallel_dispatcher.dispatch(
                        text=request.text,
                        operation=request.operation,
                        candidates=selected_candidates
                    )
                    
                    # PDCAメトリクス記録
                    log_pdca_metrics({
                        "operation": request.operation,
                        "parallel_mode": True,
                        "success": result.get("status") == "ok",
                        "selected_minis": [c[0] for c in selected_candidates]
                    })
                    
                    return finalize_commander_response(result, request, cursor_context_meta)
                else:
                    logger.info(f"[Commander] Only {len(commit_candidates)} commit mini(s) available, using single mode")
            
            except HTTPException:
                raise
            except Exception as e:
                logger.warning(f"[Commander] ParallelDispatcher failed, falling back to single mode: {e}")
                # フォールバック: 通常のパイプライン
        
        # Depth Loop Engine を使用するかどうかを判定
        if DEPTH_LOOP_AVAILABLE:
            try:
                # ContextBundle を生成
                context_bundle = None
                if CONTEXT_INJECTOR_AVAILABLE:
                    try:
                        context_bundle = build_context_bundle(request.text, request.operation)
                        logger.info(f"[Commander] Context bundle created for depth loop")
                    except Exception as e:
                        logger.warning(f"[Commander] Failed to create context bundle for depth loop: {e}")
                
                # 難易度を推定
                difficulty = estimate_task_difficulty(request.text, request.operation)
                
                # 深度プランを選択
                depth_plan = select_depth_plan(request.operation, difficulty)
                
                logger.info(f"[DepthLoop] operation={request.operation} difficulty={difficulty:.3f} mode={depth_plan.mode} loops={depth_plan.loops}")
                
                # ベースパイプライン関数をラップ
                def base_pipeline_fn(text: str, operation: str, context_bundle: Optional[Any], extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
                    # extra パラメータは現時点では使用しないが、将来の拡張用に保持
                    # Auto Depth Loop: optionsを渡す
                    return run_clarify_commit_pipeline(text, operation, options=options)
                
                # 深度ループを実行
                result = run_depth_loop(
                    base_pipeline_fn,
                    request.text,
                    request.operation,
                    context_bundle,
                    depth_plan,
                    logger=logger
                )
                
                # UTF-8 エンコーディングを保証して返す
                return finalize_commander_response(result, request, cursor_context_meta)
            except Exception as e:
                logger.warning(f"[Commander] Depth loop engine failed: {e}, falling back to single pipeline")
                # フォールバック: 通常のパイプライン
                result = run_clarify_commit_pipeline(request.text, request.operation, options=options)
                
                # フィードバックフック（成功かどうか簡易記録）
                if DEPTH_POLICY_AVAILABLE and depth_policy is not None:
                    try:
                        depth_policy.update_from_feedback(
                            used_depth=desired_depth,
                            success=result.get("status") == "ok",
                            meta={"operation": request.operation},
                        )
                    except Exception:
                        pass
                
                payload = {
                    "status": "ok",
                    "operation": request.operation,
                    "used_depth": desired_depth,
                    **result
                }
                return finalize_commander_response(payload, request, cursor_context_meta)
        else:
            # Depth Loop Engine が利用できない場合は通常のパイプライン
            logger.info(f"[Commander] Running clarify-commit pipeline for operation: {request.operation}")
            result = run_clarify_commit_pipeline(request.text, request.operation, options=options)
            
            # フィードバックフック（成功かどうか簡易記録）
            if DEPTH_POLICY_AVAILABLE and depth_policy is not None:
                try:
                    depth_policy.update_from_feedback(
                        used_depth=desired_depth,
                        success=result.get("status") == "ok",
                        meta={"operation": request.operation},
                    )
                except Exception:
                    pass
            
            payload = {
                "status": "ok",
                "operation": request.operation,
                "used_depth": desired_depth,
                **result
            }
            return finalize_commander_response(payload, request, cursor_context_meta)
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"[Commander] Run failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


class LaunchStudioRequest(BaseModel):
    operation: str = "launch_studio"
    studio_path: Optional[str] = None


@app.post("/commander/launch_studio")
async def launch_studio(request: LaunchStudioRequest) -> Dict[str, Any]:
    """
    Streamlit + EnvFixMini を起動する補助ルート
    """
    studio_root = Path(request.studio_path).expanduser() if request.studio_path else PROJECT_ROOT / "no_stall_studio"
    script_path = studio_root / "start_app.ps1"
    if not script_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"launch script not found at {script_path}"
        )

    cmd = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(script_path)
    ]
    try:
        subprocess.Popen(cmd)
        logger.info(f"[Commander] launch_studio triggered via {script_path}")
    except Exception as exc:
        logger.error(f"[Commander] Failed to start studio: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

    return {
        "status": "ok",
        "operation": request.operation,
        "script": str(script_path),
        "message": "Streamlit + EnvFixMini を起動しました"
    }


@app.post("/commander/launch_envfix_safe")
async def launch_envfix_safe() -> Dict[str, Any]:
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "minis.mini_envfix.app:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8310",
        "--reload",
    ]
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info("[Commander] EnvFixMini safe launch requested")
    except Exception as exc:
        logger.error(f"[Commander] Failed to start EnvFixMini safely: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

    return {"status": "ok", "message": "EnvFixMini をサイレント起動しました"}


@app.post("/commander/scan_models")
async def scan_ollama_models() -> Dict[str, Any]:
    try:
        resp = requests.get("http://127.0.0.1:8310/ollama/models", timeout=3)
        resp.raise_for_status()
        data = resp.json()
        return {"status": "ok", "models": data.get("models", [])}
    except Exception as exc:
        logger.error(f"[Commander] scan_models failed: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


# ====== Startup ======
def load_initial_hub_data():
    """
    Hub APIからELO/Synergyの初期データを読み込む
    Commander起動時にHubの最新状態を同期する
    """
    global elo_ratings, pair_synergy_map
    
    try:
        logger.info("[Commander] Loading initial ELO/Synergy data from Hub...")
        
        # ELOレーティングの同期
        try:
            resp = requests.get(f"{HUB_API_URL}/api/minis/elo", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                elo_data = data.get("elo_ratings", {})
                elo_ratings.update(elo_data)  # ★ Hubの値をCommanderに反映
                logger.info(f"[Commander] Loaded ELO from Hub: {len(elo_data)} entries")
                logger.debug(f"[Commander] ELO data: {elo_data}")
            else:
                logger.warning(f"[Commander] Failed to load ELO from Hub: status={resp.status_code}")
        except Exception as e:
            logger.warning(f"[Commander] ELO sync failed: {e}")
        
        # Synergyマップの同期
        try:
            resp = requests.get(f"{HUB_API_URL}/api/minis/synergy", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                synergy_data = data.get("synergy_map", {})
                # Hub APIの形式（mini_a -> mini_b -> {"success_rate": value}）を
                # Commanderの形式（mini_a -> mini_b -> value）に変換
                pair_synergy_map.clear()
                for mini_a, synergy_dict in synergy_data.items():
                    pair_synergy_map[mini_a] = {}
                    for mini_b, synergy_value in synergy_dict.items():
                        if isinstance(synergy_value, dict):
                            pair_synergy_map[mini_a][mini_b] = synergy_value.get("success_rate", 0.5)
                        else:
                            pair_synergy_map[mini_a][mini_b] = synergy_value
                logger.info(f"[Commander] Loaded Synergy from Hub: {len(synergy_data)} entries")
                logger.debug(f"[Commander] Synergy data: {synergy_data}")
            else:
                logger.warning(f"[Commander] Failed to load Synergy from Hub: status={resp.status_code}")
        except Exception as e:
            logger.warning(f"[Commander] Synergy sync failed: {e}")
        
        # Hub APIの/api/minis/listからELO/Synergyを確認
        try:
            resp = requests.get(f"{HUB_API_URL}/api/minis/list", timeout=5)
            if resp.status_code == 200:
                data = resp.json()
                minis = data.get("minis", {})
                logger.info(f"[Commander] Hub has {len(minis)} minis registered")
                # 各MiniのELO/Synergyをログに記録
                for mini_id, mini_info in minis.items():
                    elo = mini_info.get("elo", 0)
                    synergy = mini_info.get("synergy", {})
                    if elo > 0 or synergy:
                        logger.info(f"[Commander] {mini_id}: elo={elo}, synergy={synergy}")
        except Exception as e:
            logger.warning(f"[Commander] Failed to verify Hub data: {e}")
            
    except Exception as e:
        logger.error(f"[Commander] Initial Hub data sync failed: {e}")


# ====== Structure Check Stubs ======
# 構造チェッカー用のスタブ関数（正式実装は後で追加予定）
def run_clarify_commit_flow(*args, **kwargs):
    """
    構造チェッカー用のスタブ関数
    
    Parameters
    ----------
    *args : Any
        可変長引数
    **kwargs : Any
        キーワード引数
    
    Returns
    -------
    Dict[str, Any]
        スタブレスポンス
    """
    logger.warning("[Commander] run_clarify_commit_flow called (stub implementation)")
    return {
        "status": "stub",
        "detail": "run_clarify_commit_flow not implemented yet",
        "message": "This is a temporary stub function for structure check compatibility"
    }


def run_parallel_commit_flow(*args, **kwargs):
    """
    構造チェッカー用のスタブ関数
    
    Parameters
    ----------
    *args : Any
        可変長引数
    **kwargs : Any
        キーワード引数
    
    Returns
    -------
    Dict[str, Any]
        スタブレスポンス
    """
    logger.warning("[Commander] run_parallel_commit_flow called (stub implementation)")
    return {
        "status": "stub",
        "detail": "run_parallel_commit_flow not implemented yet",
        "message": "This is a temporary stub function for structure check compatibility"
    }


# Commander Recovery System のインポート
try:
    from .commander_recovery import CommanderRecovery, load_config as load_recovery_config
    COMMANDER_RECOVERY_AVAILABLE = True
    logger.info("[Commander] Recovery system available")
except ImportError:
    COMMANDER_RECOVERY_AVAILABLE = False
    logger.warning("[Commander] Recovery system not available")

# Recovery システムのグローバル変数
# 型アノテーション: CommanderRecovery が利用可能な場合のみ型付け
if COMMANDER_RECOVERY_AVAILABLE and 'CommanderRecovery' in globals():
    _recovery_system: Optional[CommanderRecovery] = None
else:
    _recovery_system: Optional[Any] = None
_recovery_thread: Optional[threading.Thread] = None

@app.on_event("startup")
async def startup():
    """起動時の初期化"""
    logger.info("[Commander] NoStall Commander starting")
    logger.info(f"[Commander] Hub API URL: {HUB_API_URL}")
    logger.info(f"[Commander] ParallelDispatcher: {'enabled' if _parallel_dispatcher else 'disabled'}")
    
    # RecoveryLog DB初期化
    try:
        from no_stall_ai.no_stall.utils.recovery_log_store import init_db
        init_db()
        logger.info("[Commander] RecoveryLog DB initialized")
    except ImportError:
        try:
            from no_stall.utils.recovery_log_store import init_db
            init_db()
            logger.info("[Commander] RecoveryLog DB initialized")
        except ImportError:
            logger.warning("[Commander] RecoveryLog store not available")
    
    # Hub APIからELO/Synergyの初期データを読み込む
    load_initial_hub_data()
    
    # Zero-Token Router の初期化
    global _zero_token_router
    if ZERO_TOKEN_AVAILABLE:
        try:
            import json
            from pathlib import Path
            import traceback
            
            # commander_config.json を読み込む
            # パスを複数パターンで試す（configs/ を優先、no_stall_ai/configs/ も確認）
            
            # デバッグ: 現在のパス情報を出力
            import os
            logger.info(f"[DEBUG] CWD = {os.getcwd()}")
            logger.info(f"[DEBUG] __file__ = {__file__}")
            logger.info(f"[DEBUG] BASE = {BASE}")
            logger.info(f"[DEBUG] Possible config paths:")
            
            possible_paths = [
                BASE / "configs" / "commander_config.json",  # プロジェクトルートのconfigs/
                BASE.parent / "configs" / "commander_config.json",  # プロジェクトルートのconfigs/（親ディレクトリ）
                Path(__file__).parent.parent / "configs" / "commander_config.json",  # no_stall_ai/configs/
                Path(__file__).parent.parent.parent / "configs" / "commander_config.json",  # compression_project/configs/
                Path.cwd() / "configs" / "commander_config.json",
                BASE / "commander_config.json",
                Path(__file__).parent.parent / "commander_config.json",
                Path.cwd() / "commander_config.json",
            ]
            
            # デバッグ: 各パスの存在確認
            for i, p in enumerate(possible_paths):
                exists = p.exists() if p else False
                logger.info(f"  [{i}] {p} | Exists: {exists}")
            
            config_path = None
            for path in possible_paths:
                if path.exists():
                    config_path = path
                    logger.info(f"[Commander] Found commander_config.json at: {config_path}")
                    break
            
            if config_path and config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    mini_configs = json.load(f)
                
                # zero_token_minis フィールドがある場合はそれを使用、なければ全Miniを使用
                zero_token_mini_names = mini_configs.get("zero_token_minis", [])
                
                # "minis" 辞書がある場合はそれを使用（launch_all.py対応）
                minis_dict = mini_configs.get("minis", {})
                
                if zero_token_mini_names:
                    # zero_token_minis で指定されたMiniのみを使用
                    logger.info(f"[Commander] Using zero_token_minis field: {len(zero_token_mini_names)} minis")
                    
                    # "minis" 辞書がある場合はそれから取得、なければトップレベルから取得
                    if minis_dict:
                        target_minis = {name: minis_dict.get(name, {}) for name in zero_token_mini_names if name in minis_dict}
                    else:
                        # トップレベルのMini名（"ClarifyMini"形式）から取得
                        # zero_token_mini_namesは"clarify"形式なので、"ClarifyMini"に変換
                        target_minis = {}
                        for name in zero_token_mini_names:
                            # "clarify" -> "ClarifyMini" に変換
                            mini_name = name.capitalize() + "Mini" if not name.endswith("Mini") else name
                            if mini_name in mini_configs:
                                target_minis[name] = mini_configs[mini_name]
                else:
                    # zero_token_minis がない場合は、Mini名で終わるものすべてを使用
                    logger.info(f"[Commander] zero_token_minis field not found, using all Mini entries")
                    if minis_dict:
                        # "minis" 辞書がある場合はそれを使用
                        target_minis = minis_dict
                    else:
                        # トップレベルのMini名（"ClarifyMini"形式）を使用
                        target_minis = {name: config for name, config in mini_configs.items() if name.endswith("Mini") or name in ["Commander", "Hub"]}
                
                # Mini 設定を Zero-Token Router 用に変換（ID情報も含める）
                router_config = {}
                for mini_name, config in target_minis.items():
                    port = config.get("port")
                    if port and (mini_name.endswith("Mini") or mini_name in ["Commander", "Hub"]):
                        op_name = mini_name.replace("Mini", "").lower()
                        router_config[op_name] = {
                            "port": port,
                            "url": f"http://127.0.0.1:{port}",
                            "service_type": config.get("service_type"),  # ID情報を追加
                            "instance_id": config.get("instance_id"),     # ID情報を追加
                        }
                
                logger.info(f"[Commander] Zero-Token Router config: {list(router_config.keys())}")
                base_router = ZeroTokenRouter(mini_configs=router_config)
                
                # ZeroTokenRouterV2 を使用するかどうか（環境変数で制御）
                use_v2 = os.getenv("USE_ZERO_TOKEN_V2", "false").lower() == "true"
                if use_v2 and ZERO_TOKEN_V2_AVAILABLE and ZeroTokenRouterV2:
                    _zero_token_router = ZeroTokenRouterV2(base_router=base_router)
                    logger.info(f"[Commander] Zero-Token Router V2 initialized (Latent compression enabled)")
                else:
                    _zero_token_router = base_router
                    logger.info(f"[Commander] Zero-Token Router V1 initialized")
                
                logger.info(f"[Commander] Zero-Token Router initialized with {len(router_config)} minis: {list(router_config.keys())}")
            else:
                logger.warning("[Commander] commander_config.json not found, using default Zero-Token Router")
                logger.warning(f"[Commander] Searched paths: {[str(p) for p in possible_paths]}")
                base_router = ZeroTokenRouter()
                
                # ZeroTokenRouterV2 を使用するかどうか（環境変数で制御）
                use_v2 = os.getenv("USE_ZERO_TOKEN_V2", "false").lower() == "true"
                if use_v2 and ZERO_TOKEN_V2_AVAILABLE and ZeroTokenRouterV2:
                    _zero_token_router = ZeroTokenRouterV2(base_router=base_router)
                    logger.info("[Commander] Zero-Token Router V2 initialized with default config (Latent compression enabled)")
                else:
                    _zero_token_router = base_router
                    logger.info("[Commander] Zero-Token Router V1 initialized with default config")
        except Exception as e:
            logger.error(f"[Commander] Failed to initialize Zero-Token Router: {e}")
            logger.error(f"[Commander] Traceback: {traceback.format_exc()}")
            _zero_token_router = None
    else:
        logger.warning("[Commander] Zero-Token Router not available (import failed)")
    
    # Pattern Control API の統合
    try:
        from .pattern_api import router as pattern_router
        app.include_router(pattern_router)
        logger.info("[Commander] Pattern Control API mounted at /pattern")
    except ImportError as e:
        logger.warning(f"[Commander] Pattern Control API not available: {e}")
    
    # Commander Recovery System を起動（オプション）
    if COMMANDER_RECOVERY_AVAILABLE:
        try:
            recovery_config = load_recovery_config()
            global _recovery_system, _recovery_thread
            
            _recovery_system = CommanderRecovery(recovery_config)
            
            # バックグラウンドスレッドで recovery loop を起動
            _recovery_thread = threading.Thread(
                target=_recovery_system.recovery_loop,
                daemon=True,
                name="CommanderRecovery"
            )
            _recovery_thread.start()
            logger.info("[Commander] Recovery system started in background thread")
        except FileNotFoundError:
            logger.warning("[Commander] commander_config.json not found, recovery system disabled")
        except Exception as e:
            logger.warning(f"[Commander] Failed to start recovery system: {e}")
    
    # AutoHealMiniのステータス確認
    try:
        auto_heal_status = _auto_heal_client.get_status()
        if auto_heal_status:
            heal_enabled = auto_heal_status.get("heal_enabled", False)
            thread_alive = auto_heal_status.get("thread_alive", False)
            if heal_enabled and thread_alive:
                logger.info(
                    f"[Commander] AutoHealMini is running: "
                    f"heal_enabled={heal_enabled}, thread_alive={thread_alive}"
                )
            else:
                logger.warning(
                    f"[Commander] AutoHealMini is not fully active: "
                    f"heal_enabled={heal_enabled}, thread_alive={thread_alive}"
                )
        else:
            logger.warning("[Commander] AutoHealMini is not available")
    except Exception as e:
        logger.debug(f"[Commander] AutoHealMini status check failed: {e}")


@app.get("/commander/autoheal/status")
async def autoheal_status() -> Dict[str, Any]:
    """AutoHealMiniのステータスを取得"""
    try:
        status = _auto_heal_client.get_status()
        if status:
            return {
                "status": "ok",
                "autoheal_status": status,
                "auto_heal_mini_url": AUTO_HEAL_MINI_URL
            }
        else:
            return {
                "status": "error",
                "message": "AutoHealMini is not available",
                "auto_heal_mini_url": AUTO_HEAL_MINI_URL
            }
    except Exception as e:
        logger.error(f"[Commander] Error getting autoheal status: {e}")
        return {
            "status": "error",
            "message": str(e),
            "auto_heal_mini_url": AUTO_HEAL_MINI_URL
        }


@app.post("/commander/autoheal/trigger")
async def trigger_autoheal_cycle() -> Dict[str, Any]:
    """AutoHealMiniの治癒サイクルを手動実行"""
    try:
        result = _auto_heal_client.trigger_cycle()
        if result:
            return {
                "status": "ok",
                "result": result,
                "auto_heal_mini_url": AUTO_HEAL_MINI_URL
            }
        else:
            return {
                "status": "error",
                "message": "Failed to trigger heal cycle",
                "auto_heal_mini_url": AUTO_HEAL_MINI_URL
            }
    except Exception as e:
        logger.error(f"[Commander] Error triggering autoheal cycle: {e}")
        return {
            "status": "error",
            "message": str(e),
            "auto_heal_mini_url": AUTO_HEAL_MINI_URL
        }


@app.post("/commander/autoheal/start")
async def start_autoheal() -> Dict[str, Any]:
    """AutoHealMiniの治癒ループを開始"""
    try:
        success = _auto_heal_client.start_heal()
        if success:
            logger.info("[Commander] AutoHealMini heal loop started")
            return {
                "status": "ok",
                "message": "Heal loop started",
                "auto_heal_mini_url": AUTO_HEAL_MINI_URL
            }
        else:
            return {
                "status": "error",
                "message": "Failed to start heal loop",
                "auto_heal_mini_url": AUTO_HEAL_MINI_URL
            }
    except Exception as e:
        logger.error(f"[Commander] Error starting autoheal: {e}")
        return {
            "status": "error",
            "message": str(e),
            "auto_heal_mini_url": AUTO_HEAL_MINI_URL
        }


@app.post("/commander/autoheal/stop")
async def stop_autoheal() -> Dict[str, Any]:
    """AutoHealMiniの治癒ループを停止"""
    try:
        success = _auto_heal_client.stop_heal()
        if success:
            logger.info("[Commander] AutoHealMini heal loop stopped")
            return {
                "status": "ok",
                "message": "Heal loop stopped",
                "auto_heal_mini_url": AUTO_HEAL_MINI_URL
            }
        else:
            return {
                "status": "error",
                "message": "Failed to stop heal loop",
                "auto_heal_mini_url": AUTO_HEAL_MINI_URL
            }
    except Exception as e:
        logger.error(f"[Commander] Error stopping autoheal: {e}")
        return {
            "status": "error",
            "message": str(e),
            "auto_heal_mini_url": AUTO_HEAL_MINI_URL
        }


@app.on_event("shutdown")
async def shutdown():
    """Commander 停止時の処理"""
    global _recovery_system
    if _recovery_system:
        _recovery_system.stop()
        logger.info("[Commander] Recovery system stopped")


# ====== Main ======
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("NoStall Commander を起動します...")
    print(f"Port: {COMMANDER_PORT}")
    print(f"Hub API: {HUB_API_URL}")
    print("=" * 60)
    license_status = check_license_on_startup()
    print("[Startup] License check result:", license_status)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=COMMANDER_PORT,
        log_level="info"
    )
