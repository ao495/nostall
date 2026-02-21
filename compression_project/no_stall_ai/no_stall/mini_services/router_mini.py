"""
router_mini.py
Router Mini Service - FastAPI アプリケーション

Hub / Commander / Mini クラスタを監視・自動復旧するルーティングサービス
"""
import sys
import os
import subprocess
import requests
import asyncio
import time
from pathlib import Path
from typing import Optional, Dict, Any, List
import httpx
import logging

# プロジェクトルートをパスに追加
# router_mini.py: no_stall_ai/no_stall/mini_services/router_mini.py
# parents[0] = router_mini.py
# parents[1] = mini_services
# parents[2] = no_stall
# parents[3] = no_stall_ai
# parents[4] = compression_project
BASE = Path(__file__).resolve().parents[4]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# hub_api.pyのコンテキスト対応Routerをインポート
try:
    from no_stall_ai.no_stall.hub_api import select_best_mini as hub_select_best_mini
    CONTEXT_ROUTER_AVAILABLE = True
except ImportError:
    CONTEXT_ROUTER_AVAILABLE = False
    logger.warning("[RouterMini] Context-aware router not available, using fallback")

# ログ設定
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)

# FastAPI アプリの作成
app = FastAPI(
    title="Router Mini Service",
    description="Router Mini - クラスタ監視・自動復旧・ルーティングサービス",
    version="1.0.0"
)

# ====== 設定 ======
HUB_URL = "http://127.0.0.1:8100"
COMMANDER_URL = "http://127.0.0.1:8200"
ROUTER_PORT = int(os.getenv("ROUTER_PORT", "8400"))

# プロジェクトルートとディレクトリ
PROJECT_ROOT = BASE
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
MANUAL_STOP_DIR = PROJECT_ROOT / "manual_stop"

# 監視ループの状態
_monitor_task: Optional[asyncio.Task] = None
_monitor_running = False

# ====== ability → operation マッピング ======
ABILITY_TO_OPERATION_MAP = {
    "commit": ["generate", "create", "write"],
    "clarify": ["summarize", "explain", "analyze"],
    "finalize": ["refine", "polish", "complete"],
    "judge": ["evaluate", "assess", "review"],
    "code_diff": ["diff", "compare", "patch"],
}

def map_ability_to_operation(ability: str, operation: Optional[str] = None) -> Optional[str]:
    """
    abilityをoperationにマッピング（柔軟な仕組み）
    
    Parameters
    ----------
    ability : str
        能力種別（"commit", "clarify"など）
    operation : Optional[str]
        既存のoperation（あれば優先）
    
    Returns
    -------
    Optional[str]
        マッピングされたoperation
    """
    if operation:
        return operation
    
    # abilityからoperationを推測
    if ability in ABILITY_TO_OPERATION_MAP:
        # 最初の候補を返す（実際にはコンテキストに応じて選択可能）
        return ABILITY_TO_OPERATION_MAP[ability][0]
    
    return None


# ====== リクエストモデル ======
class RouteRequest(BaseModel):
    """ルーティングリクエストモデル"""
    ability: str  # "commit" | "clarify" | "finalize"（希望する能力、必須条件ではない）
    payload: Dict[str, Any] = {}
    operation: Optional[str] = None  # "summarize", "generate", "translate" など
    text_length: Optional[int] = None  # テキスト長（文字数 or トークン数）
    context: Optional[Dict[str, Any]] = None  # 追加のコンテキスト情報


class StopRequest(BaseModel):
    """停止リクエストモデル（オプション）"""
    reason: Optional[str] = None


# ====== ヘルパー関数 ======
def ensure_manual_stop_dir():
    """manual_stopディレクトリを確保"""
    MANUAL_STOP_DIR.mkdir(parents=True, exist_ok=True)


def check_manual_stop_flag(component_id: str) -> bool:
    """
    手動停止フラグが存在するかチェック
    
    Parameters
    ----------
    component_id : str
        コンポーネントID（"hub", "commander", "mini_commit_001"など）
    
    Returns
    -------
    bool
        フラグが存在する場合True
    """
    flag_file = MANUAL_STOP_DIR / f"{component_id}.flag"
    return flag_file.exists()


def set_manual_stop_flag(component_id: str):
    """
    手動停止フラグを設定
    
    Parameters
    ----------
    component_id : str
        コンポーネントID
    """
    ensure_manual_stop_dir()
    flag_file = MANUAL_STOP_DIR / f"{component_id}.flag"
    flag_file.touch()
    logger.info(f"[ManualStop] Set flag for {component_id}")


def clear_manual_stop_flag(component_id: str):
    """
    手動停止フラグをクリア
    
    Parameters
    ----------
    component_id : str
        コンポーネントID
    """
    flag_file = MANUAL_STOP_DIR / f"{component_id}.flag"
    if flag_file.exists():
        flag_file.unlink()
        logger.info(f"[ManualStop] Cleared flag for {component_id}")


def check_hub_health() -> bool:
    """Hubのヘルスチェック"""
    try:
        resp = requests.get(f"{HUB_URL}/health", timeout=2)
        return resp.status_code == 200
    except Exception:
        return False


def check_commander_health() -> bool:
    """Commanderのヘルスチェック"""
    try:
        # Commanderのエンドポイントを確認（commander.pyの構造に依存）
        # まずHub経由でMiniステータスを取得してみる
        resp = requests.get(f"{HUB_URL}/commander/minis/status", timeout=2)
        if resp.status_code == 200:
            return True
        # 直接Commanderのエンドポイントを確認
        resp = requests.get(f"{COMMANDER_URL}/health", timeout=2)
        return resp.status_code == 200
    except Exception:
        return False


def get_minis_status() -> Dict[str, Any]:
    """Mini群のステータスを取得"""
    try:
        resp = requests.get(f"{HUB_URL}/commander/minis/status", timeout=5)
        if resp.status_code == 200:
            return resp.json()
        return {"status": "error", "minis": []}
    except Exception as e:
        logger.error(f"Failed to get minis status: {e}")
        return {"status": "error", "minis": []}


def start_hub():
    """Hubを起動"""
    if check_manual_stop_flag("hub"):
        logger.info("[AutoStart] Hub is manually stopped, skipping auto-start")
        return False
    
    try:
        # scripts/run_hub.ps1があればそれを使う
        hub_script = SCRIPTS_DIR / "run_hub.ps1"
        if hub_script.exists():
            subprocess.Popen(
                [
                    "powershell",
                    "-ExecutionPolicy", "Bypass",
                    "-File", str(hub_script)
                ],
                cwd=str(PROJECT_ROOT),
                creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
            )
            logger.info("[AutoStart] Started Hub via run_hub.ps1")
        else:
            # 直接uvicornで起動
            subprocess.Popen(
                [
                    "python",
                    "-m", "uvicorn",
                    "no_stall_ai.no_stall.hub_api:app",
                    "--host", "127.0.0.1",
                    "--port", "8100"
                ],
                cwd=str(PROJECT_ROOT),
                creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
            )
            logger.info("[AutoStart] Started Hub via uvicorn")
        return True
    except Exception as e:
        logger.error(f"[AutoStart] Failed to start Hub: {e}")
        return False


def start_commander():
    """Commanderを起動"""
    if check_manual_stop_flag("commander"):
        logger.info("[AutoStart] Commander is manually stopped, skipping auto-start")
        return False
    
    try:
        # scripts/run_commander.ps1があればそれを使う
        commander_script = SCRIPTS_DIR / "run_commander.ps1"
        if commander_script.exists():
            subprocess.Popen(
                [
                    "powershell",
                    "-ExecutionPolicy", "Bypass",
                    "-File", str(commander_script)
                ],
                cwd=str(PROJECT_ROOT),
                creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
            )
            logger.info("[AutoStart] Started Commander via run_commander.ps1")
        else:
            # 直接uvicornで起動（commander.pyがFastAPIアプリとして動作する場合）
            subprocess.Popen(
                [
                    "python",
                    "-m", "uvicorn",
                    "no_stall_ai.no_stall.commander:app",
                    "--host", "127.0.0.1",
                    "--port", "8200"
                ],
                cwd=str(PROJECT_ROOT),
                creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
            )
            logger.info("[AutoStart] Started Commander via uvicorn")
        return True
    except Exception as e:
        logger.error(f"[AutoStart] Failed to start Commander: {e}")
        return False


def start_mini(mini_id: str) -> bool:
    """
    Miniを起動
    
    Parameters
    ----------
    mini_id : str
        Mini ID（例: "mini_commit_001"）
    
    Returns
    -------
    bool
        起動成功時True
    """
    if check_manual_stop_flag(mini_id):
        logger.info(f"[AutoStart] Mini '{mini_id}' is manually stopped, skipping auto-start")
        return False
    
    try:
        # scripts/run_mini_<mini_id>.ps1を探す
        script_name = f"run_{mini_id}.ps1"
        script_path = SCRIPTS_DIR / script_name
        
        if not script_path.exists():
            logger.warning(f"[AutoStart] Script not found: {script_path}")
            return False
        
        subprocess.Popen(
            [
                "powershell",
                "-ExecutionPolicy", "Bypass",
                "-File", str(script_path)
            ],
            cwd=str(PROJECT_ROOT),
            creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
        )
        logger.info(f"[AutoStart] Started Mini '{mini_id}' via {script_name}")
        return True
    except Exception as e:
        logger.error(f"[AutoStart] Failed to start Mini '{mini_id}': {e}")
        return False


def select_best_mini(
    ability: str,
    minis: List[Dict[str, Any]],
    operation: Optional[str] = None,
    text_length: Optional[int] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    最適なMiniを選択（コンテキスト対応Router）
    
    コンテキスト対応Routerが利用可能な場合はそれを使用し、
    そうでない場合は従来のロジックにフォールバック
    
    Parameters
    ----------
    ability : str
        必要な能力（"commit", "clarify", "finalize"など）
    minis : List[Dict[str, Any]]
        Mini情報のリスト
    operation : Optional[str]
        タスク種別（"summarize", "generate", "translate" など）
    text_length : Optional[int]
        テキスト長（文字数 or トークン数）
    context : Optional[Dict[str, Any]]
        追加のコンテキスト情報
    
    Returns
    -------
    Optional[Dict[str, Any]]
        選択されたMini情報、見つからない場合None
    """
    # コンテキスト対応Routerが利用可能な場合
    if CONTEXT_ROUTER_AVAILABLE:
        try:
            # hub_api.pyのselect_best_miniを使用
            # ただし、hub_api.pyはmini_registryを使用するため、
            # ここでは従来のロジックにフォールバック
            # （将来的にはHub API経由で呼び出すことも可能）
            pass
        except Exception as e:
            logger.warning(f"[RouterMini] Context router failed: {e}, using fallback")
    
    # 汎用Mini × 状況依存の役割チェンジ（役割固定ロジックを削除）
    candidates = []
    for mini in minis:
        abilities = mini.get("abilities", [])
        status = mini.get("status", "unknown")
        
        # ステータスチェックのみ（abilityフィルタリングは削除）
        if status == "idle":
            load = mini.get("load", 0)
            score = mini.get("score", 0.0)
            
            # abilityマッチングボーナス（必須条件ではなく優先度調整）
            ability_bonus = 0.0
            if ability and abilities:
                if ability in abilities:
                    # 希望するabilityを持っている場合はボーナス
                    ability_bonus = 0.2
                else:
                    # 持っていない場合もペナルティは軽く（汎用性を重視）
                    ability_bonus = -0.05
            
            # コンテキストスコアを計算（簡易版）
            context_score = 0.5  # デフォルト値
            
            # operation別のスコア調整
            if operation:
                # operation別の成功率を考慮（簡易版）
                # 実際の実装では、mini_infoからoperation別の成功率を取得
                operation_success_rate = mini.get("operation_success_rate", {}).get(operation, 0.5)
                context_score = operation_success_rate
            
            # text_length別のスコア調整
            if text_length is not None:
                delay_sec = mini.get("delay_sec", 5.0)
                avg_latency = delay_sec * 1000
                
                if text_length < 500:
                    # 短文の場合は低レイテンシが有利
                    length_score = 1.0 / (avg_latency / 1000.0 + 0.1)
                    length_score = min(1.0, length_score)
                else:
                    # 長文の場合は安定性重視
                    stability = mini.get("stability", 0.5)
                    length_score = stability
            
                # コンテキストスコアに長さ適性を反映
                context_score = context_score * 0.7 + length_score * 0.3
            
            # 負荷ペナルティを計算（負荷ベースRouter）
            load_penalty = 0.0
            MAX_LOAD = 20  # 60秒で20 dispatch = 最大負荷
            recent_dispatch_count = mini.get("recent_dispatch_count", 0)
            if recent_dispatch_count > 0:
                load_penalty = min(1.0, recent_dispatch_count / MAX_LOAD)
            
            # Cooldownチェック
            cooldown_until_ts = mini.get("cooldown_until_ts", 0.0)
            current_time = time.time()
            if cooldown_until_ts > current_time:
                continue  # Cooldown中のMiniは候補から除外
            
            # スコアを合成（ability_bonusと負荷ペナルティを追加）
            base_score = score * 0.5 + context_score * 0.4 + ability_bonus * 0.1
            combined_score = base_score * (1.0 - 0.3 * load_penalty)  # 最大30%の減点
            
            candidates.append((mini, combined_score, load))
    
    if not candidates:
        return None
    
    # combined_score降順、load昇順でソート
    candidates.sort(key=lambda x: (-x[1], x[2]))
    return candidates[0][0]


# ====== エンドポイント ======
@app.get("/health")
async def health():
    """
    Router Mini自身のヘルスチェック
    
    Returns
    -------
    Dict[str, str]
        ヘルスステータス
    """
    return {
        "status": "ok",
        "service": "router_mini"
    }


@app.get("/cluster/health")
async def cluster_health():
    """
    クラスタ全体のヘルスサマリ
    
    Returns
    -------
    Dict[str, Any]
        クラスタヘルス情報
    """
    hub_alive = check_hub_health()
    commander_alive = check_commander_health()
    minis_status = get_minis_status()
    
    minis_summary = {
        "total": 0,
        "available": 0,
        "busy": 0,
        "error": 0
    }
    
    if minis_status.get("status") == "ok":
        minis_summary = {
            "total": minis_status.get("total", 0),
            "available": minis_status.get("available", 0),
            "busy": minis_status.get("busy", 0),
            "error": minis_status.get("error", 0)
        }
    
    return {
        "status": "ok",
        "hub": {"alive": hub_alive},
        "commander": {"alive": commander_alive},
        "minis": minis_summary
    }


@app.post("/route")
async def route(request: RouteRequest) -> Dict[str, Any]:
    """
    ルーティングリクエストを処理
    
    Parameters
    ----------
    request : RouteRequest
        ルーティングリクエスト
    
    Returns
    -------
    Dict[str, Any]
        Miniからのレスポンス
    """
    try:
        # Miniステータスを取得
        minis_status = get_minis_status()
        if minis_status.get("status") != "ok":
            raise HTTPException(
                status_code=503,
                detail="Failed to get minis status"
            )
        
        minis = minis_status.get("minis", [])
        
        # payloadからtext_lengthを取得（あれば）
        text_length = request.text_length
        if text_length is None and request.payload:
            text_length = request.payload.get("text_length") or request.payload.get("length")
        
        # operationを取得（request.operationまたはpayloadから、なければabilityからマッピング）
        operation = request.operation
        if operation is None and request.payload:
            operation = request.payload.get("operation")
        if operation is None:
            operation = map_ability_to_operation(request.ability)
        
        # 最適なMiniを選択（コンテキスト対応）
        try:
            selected_mini = select_best_mini(
                ability=request.ability,
                minis=minis,
                operation=operation,
                text_length=text_length,
                context=request.context,
            )
        except Exception as e:
            logger.error(f"[RouterMini] Error in select_best_mini: {e}")
            # フォールバック: ステータスベースで選択（abilityフィルタリングなし）
            selected_mini = None
            for mini in minis:
                status = mini.get("status", "unknown")
                if status == "idle":
                    selected_mini = mini
                    break
        
        if not selected_mini:
            raise HTTPException(
                status_code=503,
                detail="No Mini available (all minis are busy or unavailable)"
            )
        
        mini_id = selected_mini.get("mini_id")
        endpoints = selected_mini.get("endpoints", {})
        
        # abilityに応じたエンドポイントを決定（汎用性を重視）
        endpoint_key = request.ability  # "commit", "clarify", "finalize"
        endpoint_url = None
        
        # 希望するabilityのエンドポイントを優先的に探す
        if endpoint_key in endpoints:
            endpoint_url = endpoints[endpoint_key]
        else:
            # 見つからない場合は汎用エンドポイントを探す
            # "task"や"process"などの汎用エンドポイントを優先
            generic_endpoints = ["task", "process", "execute", "handle"]
            for generic_key in generic_endpoints:
                if generic_key in endpoints:
                    endpoint_url = endpoints[generic_key]
                    logger.info(f"[RouterMini] Using generic endpoint '{generic_key}' for ability '{request.ability}'")
                    break
            
            # それでも見つからない場合は最初のエンドポイントを使用
            if not endpoint_url and endpoints:
                endpoint_url = list(endpoints.values())[0]
                logger.info(f"[RouterMini] Using first available endpoint for ability '{request.ability}'")
        
        if not endpoint_url:
            raise HTTPException(
                status_code=503,
                detail=f"Mini '{mini_id}' does not have any available endpoint"
            )
        
        # Miniにリクエストを転送
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                endpoint_url,
                json=request.payload
            )
            resp.raise_for_status()
            return resp.json()
    
    except httpx.HTTPError as e:
        logger.error(f"Route request failed: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"Failed to communicate with Mini: {e}"
        )
    except Exception as e:
        logger.error(f"Route request error: {e}")
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


@app.post("/stop/mini/{mini_id}")
async def stop_mini(mini_id: str, req: Optional[StopRequest] = None):
    """
    Miniの手動停止フラグを設定
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    req : Optional[StopRequest]
        停止リクエスト（オプション）
    
    Returns
    -------
    Dict[str, str]
        実行結果
    """
    set_manual_stop_flag(mini_id)
    return {
        "status": "ok",
        "message": f"Manual stop flag set for Mini '{mini_id}'"
    }


@app.post("/stop/hub")
async def stop_hub(req: Optional[StopRequest] = None):
    """
    Hubの手動停止フラグを設定
    
    Parameters
    ----------
    req : Optional[StopRequest]
        停止リクエスト（オプション）
    
    Returns
    -------
    Dict[str, str]
        実行結果
    """
    set_manual_stop_flag("hub")
    return {
        "status": "ok",
        "message": "Manual stop flag set for Hub"
    }


@app.post("/stop/commander")
async def stop_commander(req: Optional[StopRequest] = None):
    """
    Commanderの手動停止フラグを設定
    
    Parameters
    ----------
    req : Optional[StopRequest]
        停止リクエスト（オプション）
    
    Returns
    -------
    Dict[str, str]
        実行結果
    """
    set_manual_stop_flag("commander")
    return {
        "status": "ok",
        "message": "Manual stop flag set for Commander"
    }


@app.post("/resume/mini/{mini_id}")
async def resume_mini(mini_id: str):
    """
    Miniの手動停止フラグをクリア（自動復旧を再開）
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    
    Returns
    -------
    Dict[str, str]
        実行結果
    """
    clear_manual_stop_flag(mini_id)
    return {
        "status": "ok",
        "message": f"Manual stop flag cleared for Mini '{mini_id}'"
    }


@app.post("/resume/hub")
async def resume_hub():
    """
    Hubの手動停止フラグをクリア
    
    Returns
    -------
    Dict[str, str]
        実行結果
    """
    clear_manual_stop_flag("hub")
    return {
        "status": "ok",
        "message": "Manual stop flag cleared for Hub"
    }


@app.post("/resume/commander")
async def resume_commander():
    """
    Commanderの手動停止フラグをクリア
    
    Returns
    -------
    Dict[str, str]
        実行結果
    """
    clear_manual_stop_flag("commander")
    return {
        "status": "ok",
        "message": "Manual stop flag cleared for Commander"
    }


# ====== 監視ループ ======
async def monitor_loop():
    """
    バックグラウンド監視ループ
    
    Hub / Commander / Mini の状態を監視し、必要に応じて自動起動する
    """
    global _monitor_running
    
    _monitor_running = True
    logger.info("[Monitor] Starting monitor loop")
    
    while _monitor_running:
        try:
            # Hub監視
            if not check_hub_health():
                if not check_manual_stop_flag("hub"):
                    logger.warning("[Monitor] Hub is down, attempting auto-start")
                    start_hub()
                    await asyncio.sleep(5)  # 起動待機
            
            # Commander監視
            if not check_commander_health():
                if not check_manual_stop_flag("commander"):
                    logger.warning("[Monitor] Commander is down, attempting auto-start")
                    start_commander()
                    await asyncio.sleep(5)  # 起動待機
            
            # Mini監視
            minis_status = get_minis_status()
            if minis_status.get("status") == "ok":
                minis = minis_status.get("minis", [])
                for mini in minis:
                    mini_id = mini.get("mini_id")
                    status = mini.get("status", "unknown")
                    
                    # error状態のMiniをチェック
                    if status == "error":
                        if not check_manual_stop_flag(mini_id):
                            logger.warning(f"[Monitor] Mini '{mini_id}' is in error state, attempting auto-start")
                            start_mini(mini_id)
                            await asyncio.sleep(2)  # 起動待機
            
            # 3-5秒待機
            await asyncio.sleep(4)
        
        except Exception as e:
            logger.error(f"[Monitor] Error in monitor loop: {e}")
            await asyncio.sleep(5)


@app.on_event("startup")
async def startup():
    """起動時の初期化"""
    global _monitor_task
    
    ensure_manual_stop_dir()
    logger.info("[RouterMini] Starting Router Mini service")
    
    # 監視ループを開始
    _monitor_task = asyncio.create_task(monitor_loop())


@app.on_event("shutdown")
async def shutdown():
    """終了時のクリーンアップ"""
    global _monitor_running, _monitor_task
    
    _monitor_running = False
    if _monitor_task:
        _monitor_task.cancel()
        try:
            await _monitor_task
        except asyncio.CancelledError:
            pass
    logger.info("[RouterMini] Router Mini service stopped")


# ====== 起動テスト用 ======
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("Router Mini Service を起動します...")
    print(f"Port: {ROUTER_PORT}")
    print("=" * 60)
    
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=ROUTER_PORT,
        log_level="info"
    )


# ====== 動作確認手順 ======
"""
【Router Mini 動作確認手順】

1. Hub自動起動の確認:
   - Hubを停止: taskkill /F /FI "WINDOWTITLE eq *hub*"
   - Router Miniを起動: python -m uvicorn no_stall_ai.no_stall.mini_services.router_mini:app --host 127.0.0.1 --port 8400
   - ログでHubの自動起動を確認
   - GET http://127.0.0.1:8400/cluster/health でhub.aliveがtrueになることを確認

2. Commander自動起動の確認:
   - Commanderを停止（該当プロセスをkill）
   - Router Miniの監視ループがCommanderを自動起動することを確認
   - GET http://127.0.0.1:8400/cluster/health でcommander.aliveがtrueになることを確認

3. Mini自動起動の確認（フラグなし）:
   - いずれかのMiniを停止: taskkill /F /FI "WINDOWTITLE eq *mini_commit_001*"
   - manual_stop/mini_commit_001.flagが存在しないことを確認
   - Router Miniの監視ループがMiniを自動起動することを確認
   - GET http://127.0.0.1:8400/cluster/health でminis.availableが増えることを確認

4. Mini自動起動の抑制確認（フラグあり）:
   - 手動停止フラグを設定: POST http://127.0.0.1:8400/stop/mini/mini_commit_001
   - manual_stop/mini_commit_001.flagが作成されることを確認
   - Miniを停止: taskkill /F /FI "WINDOWTITLE eq *mini_commit_001*"
   - Router Miniが自動起動しないことを確認（ログで確認）
   - フラグをクリア: POST http://127.0.0.1:8400/resume/mini/mini_commit_001
   - 再度自動起動が有効になることを確認

5. ルーティング機能の確認:
   - POST http://127.0.0.1:8400/route
   - Body: {"ability": "commit", "payload": {"text": "test"}}
   - 適切なMiniにルーティングされ、レスポンスが返ることを確認

6. クラスタヘルス確認:
   - GET http://127.0.0.1:8400/cluster/health
   - hub, commander, minisの状態が正しく表示されることを確認
"""

