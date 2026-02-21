from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel
from typing import Any, Dict, List, Literal, Optional
import subprocess
import json
import os
import sys
from pathlib import Path
import datetime
import time
import random
import asyncio
import requests
import httpx
import logging

# ログ設定
logger = logging.getLogger("hub_api")

# モジュール読み込み確認用ログ
print("[HubLoad] hub_api.py imported")

# Mini変異管理をインポート
try:
    from no_stall_ai.no_stall.mini_variation_manager import get_variation_manager
    VARIATION_MANAGER_AVAILABLE = True
except ImportError:
    VARIATION_MANAGER_AVAILABLE = False
    print("[hub_api] Variation manager not available, running without variations")

# Mini世代管理をインポート
try:
    from no_stall_ai.no_stall.mini_generation_manager import get_generation_manager, set_evolution_event_callback
    GENERATION_MANAGER_AVAILABLE = True
except ImportError:
    GENERATION_MANAGER_AVAILABLE = False
    print("[hub_api] Generation manager not available, running without generation management")

app = FastAPI(title="NoStall Hub API", version="1.0.0")

# ====== グローバル例外ハンドラー ======
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """予期しない例外をキャッチして、アプリケーションがクラッシュしないようにする"""
    logger.error(f"[hub_api] Unhandled exception: {exc}", exc_info=True)
    print(f"[hub_api] ERROR: Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "message": f"Internal server error: {str(exc)}",
            "type": type(exc).__name__
        }
    )


# ====== UTF-8 JSON Response Middleware ======
class Utf8JSONResponse(JSONResponse):
    """全APIレスポンスを UTF-8 + ensure_ascii=False に統一"""
    def render(self, content):
        return json.dumps(
            content,
            ensure_ascii=False  # 日本語をそのまま出力
        ).encode("utf-8")


async def utf8_middleware(request, call_next):
    """全レスポンスを Utf8JSONResponse に差し替えるミドルウェア"""
    response = await call_next(request)
    try:
        # Content-Typeがapplication/jsonの場合のみ処理
        content_type = response.headers.get("content-type", "")
        if content_type.startswith("application/json"):
            # レスポンスボディを読み取る
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            
            # JSONとしてパースして再構築
            try:
                parsed_data = json.loads(body.decode("utf-8"))
                return Utf8JSONResponse(content=parsed_data)
            except (json.JSONDecodeError, UnicodeDecodeError):
                # JSONでない場合はそのまま返す
                pass
    except Exception:
        # エラーが発生した場合は元のレスポンスをそのまま返す
        pass
    return response


# ミドルウェア適用
app.add_middleware(BaseHTTPMiddleware, dispatch=utf8_middleware)

# ====== CONFIG ======
CONTROLLER_PATH = Path(__file__).parent / "controller.py"
METRICS_FILE = Path(__file__).parent / "reports" / "metrics_log.jsonl"
MINI_STATUS_URL = "http://127.0.0.1:8000/api/minis/status"
REPORTS_DIR = Path(__file__).parent / "reports"
MINI_HEARTBEATS_FILE = REPORTS_DIR / "mini_heartbeats.jsonl"
RUN_HISTORY_FILE = REPORTS_DIR / "run_history.jsonl"
DISPATCH_LOG_FILE = REPORTS_DIR / "dispatch_log.jsonl"
DISPATCH_MULTI_LOG_FILE = REPORTS_DIR / "dispatch_multi_log.jsonl"
EVOLUTION_TIMELINE_FILE = REPORTS_DIR / "evolution_timeline.jsonl"
ROUTER_DIAGNOSTIC_FILE = REPORTS_DIR / "router_diagnostic.jsonl"

# ====== ELO/Synergy設定ファイルのパス ======
# RulesManagerMiniと同じconfigディレクトリを使用
CONFIG_DIR = Path(__file__).resolve().parent / "config"
ELO_FILE = CONFIG_DIR / "mini_elo_ratings.json"
SYNERGY_FILE = CONFIG_DIR / "mini_synergy_map.json"

# ====== Mini Registry (メモリ保持) ======
mini_registry: dict = {}

# ====== フェロモンテーブル（メモリ保持） ======
pheromone_table: Dict[str, float] = {}  # mini_id -> pheromone_weight
pheromone_decay_rate: float = 0.95  # フェロモン蒸発率（5%減衰）
last_decay_time: float = time.time()  # 最後にdecayを適用した時刻
decay_interval: float = 60.0  # decayを適用する間隔（秒）

# ====== ペア相性マップ（Mini同士のシナジー分析） ======
pair_synergy_map: Dict[str, Dict[str, Dict[str, float]]] = {}  # mini_a -> mini_b -> {"success_rate": 0.0-1.0, "count": 0}
pair_synergy_window_seconds: float = 3600.0  # 相性分析の時間ウィンドウ（1時間）
last_selected_mini_id: Optional[str] = None  # 最後に選択したMini ID（ペア相性用）

# ====== ELOレーティングシステム ======
elo_ratings: Dict[str, float] = {}  # mini_id -> ELO rating
elo_k_factor: float = 32.0  # ELO更新のK係数（標準値: 32）
elo_default_rating: float = 1500.0  # デフォルトレート

# ====== 進化タイムライン（Evolution Timeline） ======
def log_evolution_event(
    event_type: str,
    mini_id: str,
    data: Dict[str, Any],
):
    """
    進化イベントを記録（Evolution Timeline）
    
    Parameters
    ----------
    event_type : str
        イベント種別（"generation", "mutation", "synergy", "elo", "fatigue", "elimination"など）
    mini_id : str
        Mini ID
    data : Dict[str, Any]
        イベントデータ
    """
    try:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        
        event = {
            "timestamp": datetime.datetime.now().isoformat(),
            "event_type": event_type,
            "mini_id": mini_id,
            "data": data,
        }
        
        with EVOLUTION_TIMELINE_FILE.open("a", encoding="utf-8") as f:
            json.dump(event, f, ensure_ascii=False)
            f.write("\n")
            
    except Exception as e:
        logger.warning(f"[hub_api] Failed to log evolution event: {e}")

# 進化イベント記録のコールバックを設定（log_evolution_event定義後）
if GENERATION_MANAGER_AVAILABLE:
    try:
        set_evolution_event_callback(log_evolution_event)
    except Exception as e:
        logger.warning(f"[hub_api] Failed to set evolution event callback: {e}")

# ====== クラスタプロファイル設定（メモリ保持） ======
# "speed": スピード重視, "stable": 安定重視, "train": 新人育成
cluster_profile: str = "speed"

# ====== Hub State (メモリ保持) ======
hub_state = {
    "nostall": {
        "running": False,
        "last_run": None,
        "tag": None,
        "last_output": None
    }
}

# ====== Request Model ======
class CycleRequest(BaseModel):
    loops: int = 1
    verbose: bool = True

class MiniRegisterRequest(BaseModel):
    mini_id: str
    host: str
    port: int
    capabilities: list[str] = []

class MiniTaskRequest(BaseModel):
    mini_id: str
    task: str
    params: dict = {}

class DeepSeekWorkerRegisterRequest(BaseModel):
    mini_id: str
    host: str = "127.0.0.1"
    port: int
    model_path: str = "models/deepseek"
    skills: dict = {}
    experience: float = 0.0
    health: float = 1.0

class AutoCodingMiniRegisterRequest(BaseModel):
    mini_id: str
    host: str = "127.0.0.1"
    port: int
    model: str = "gpt-4o-mini"
    skills: dict = {}
    experience: float = 0.0
    health: float = 1.0

class RunCycleRequest(BaseModel):
    loops: int = 1
    verbose: bool = False

class DispatchRequest(BaseModel):
    task: str
    params: dict = {}
    operation: Optional[str] = None  # "summarize", "generate", "translate" など
    text_length: Optional[int] = None  # 入力テキストの長さ（文字数 or トークン数）
    context: Optional[dict] = None  # 追加のコンテキスト情報

class MultiDispatchRequest(BaseModel):
    task: str
    params: dict = {}
    count: int = 1

# ====== Mini Handshake Models ======
MiniStatus = Literal["idle", "busy", "error", "unknown"]

class MiniHandshakeRequest(BaseModel):
    """Mini ハンドシェイクリクエストモデル"""
    mini_id: str
    model: Optional[str] = None
    abilities: List[str] = []
    version: Optional[str] = None
    heartbeat: Optional[int] = None
    depth: Optional[int] = None  # STEP2: depth情報を追加
    endpoints: Dict[str, str] = {}

class MiniHandshakeResponse(BaseModel):
    """Mini ハンドシェイクレスポンスモデル"""
    status: str = "ok"
    assigned_role: str
    heartbeat_interval: int
    router_rules: List[str] = []

# ============================================================
# 1. /api/nostall/run-cycle  —— NoStall本体の実行（改修版）
# ============================================================
def extract_tag_from_output(output: str) -> str:
    """標準出力からtag=の行を検出してタグを抽出"""
    if not output:
        return "unknown"
    
    lines = output.split("\n")
    for line in lines:
        if "tag=" in line.lower():
            # tag=clean, tag=error などの形式から抽出
            parts = line.split("tag=")
            if len(parts) > 1:
                tag_part = parts[1].strip()
                # カンマや空白で区切られている場合を考慮
                tag = tag_part.split(",")[0].split()[0].strip()
                if tag:
                    return tag
    
    # tagが見つからない場合、エラーキーワードをチェック
    output_lower = output.lower()
    if any(keyword in output_lower for keyword in ["error", "failed", "失敗", "エラー"]):
        return "error"
    
    return "clean"


def save_run_history(loops: int, tag: str, output: str):
    """実行履歴を reports/run_history.jsonl に保存"""
    try:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        
        entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "loops": loops,
            "tag": tag,
            "output": output
        }
        
        with RUN_HISTORY_FILE.open("a", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
            f.write("\n")
    except Exception as e:
        print(f"[hub_api] WARNING: Failed to save run history: {e}")


@app.post("/api/nostall/run-cycle")
async def api_run_cycle(req: RunCycleRequest):
    """NoStall自己進化ループを実行し、結果を記録"""
    try:
        # controller.pyの存在確認
        if not CONTROLLER_PATH.exists():
            return {
                "status": "error",
                "message": f"controller.py not found at {CONTROLLER_PATH}"
            }
        
        # 実行中フラグを設定
        hub_state["nostall"]["running"] = True
        
        # コマンドを構築
        cmd = [
            "python",
            str(CONTROLLER_PATH),
            "--auto-cycle",
            "--loops",
            str(req.loops)
        ]
        if req.verbose:
            cmd.append("--verbose")
        
        # サブプロセスで実行し、標準出力をキャプチャ
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3600,  # 1時間のタイムアウト
                encoding="utf-8",
                errors="replace"
            )
            
            # 標準出力と標準エラー出力を結合
            stdout = result.stdout or ""
            stderr = result.stderr or ""
            output = stdout + stderr
            
            # タグを抽出
            tag = extract_tag_from_output(output)
            
            # 実行履歴を保存
            save_run_history(req.loops, tag, output)
            
            # Hub状態を更新
            hub_state["nostall"]["running"] = False
            hub_state["nostall"]["last_run"] = datetime.datetime.now().isoformat()
            hub_state["nostall"]["tag"] = tag
            hub_state["nostall"]["last_output"] = output[:1000]  # 最初の1000文字のみ保存
            
            # レスポンスを返す
            return {
                "status": "ok",
                "tag": tag,
                "summary": "NoStall cycle executed",
                "log_saved": True
            }
            
        except subprocess.TimeoutExpired:
            hub_state["nostall"]["running"] = False
            return {
                "status": "error",
                "message": "NoStall cycle execution timed out (exceeded 1 hour)"
            }
        except Exception as e:
            hub_state["nostall"]["running"] = False
            error_msg = str(e)
            save_run_history(req.loops, "error", f"Execution error: {error_msg}")
            hub_state["nostall"]["tag"] = "error"
            hub_state["nostall"]["last_output"] = error_msg
            return {
                "status": "error",
                "message": f"Failed to execute NoStall cycle: {error_msg}"
            }
            
    except Exception as e:
        hub_state["nostall"]["running"] = False
        return {
            "status": "error",
            "message": str(e)
        }

# ============================================================
# 1. / —— ルートエンドポイント
# ============================================================
@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "status": "hub_ready",
        "service": "NoStall Hub API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "minis_list": "/api/minis/list",
            "minis_status": "/api/minis/status",
            "registry": "/api/minis/list"
        }
    }

# ============================================================
# 2. /health —— Hub ヘルスチェックエンドポイント
# ============================================================
@app.get("/health")
async def health():
    """Hub ヘルスチェックエンドポイント"""
    return {
        "status": "ok",
        "service": "hub",
        "timestamp": datetime.datetime.now().isoformat()
    }

# ============================================================
# 2-2. /api/nostall/status —— Hub 稼働状況（簡易）
# ============================================================
@app.get("/api/nostall/status")
async def api_status():
    return {
        "status": "running",
        "timestamp": datetime.datetime.now().isoformat(),
        "controller_exists": CONTROLLER_PATH.exists(),
    }

# ============================================================
# 3. /api/nostall/metrics —— NoStallのメトリクス取得
# ============================================================
@app.get("/api/nostall/metrics")
async def api_metrics():
    if not METRICS_FILE.exists():
        return {"status": "error", "msg": "metrics_log.jsonl not found"}

    try:
        lines = METRICS_FILE.read_text().strip().split("\n")
        records = [json.loads(l) for l in lines if l.strip()]
        return {
            "status": "ok",
            "records": records[-20:]  # 最新20件だけ返す
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 4. /api/minis/status —— Mini 心拍APIを内包
# ============================================================
@app.get("/api/minis/status")
async def api_mini_status():
    try:
        r = requests.get(MINI_STATUS_URL, timeout=2)
        return r.json()
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 5. POST /api/minis/handshake —— Mini ハンドシェイク（正式登録）
# ============================================================
def _determine_role_from_abilities(abilities: List[str]) -> str:
    """
    abilities から role を決定
    
    Parameters
    ----------
    abilities : List[str]
        Mini の能力リスト
    
    Returns
    -------
    str
        決定された role
    """
    if "clarify" in abilities:
        return "clarification_specialist"
    elif "commit" in abilities:
        return "commit_specialist"
    elif "finalize" in abilities:
        return "finalize_specialist"
    elif "judge" in abilities:
        return "judge_specialist"
    elif "code_diff" in abilities or "code_patch" in abilities:
        return "code_specialist"
    else:
        return "general_mini"


@app.post("/api/minis/handshake", response_model=MiniHandshakeResponse)
async def api_mini_handshake(req: MiniHandshakeRequest):
    """
    Mini ハンドシェイクエンドポイント
    
    Mini が起動時に自己紹介を行い、NoStall に登録されます。
    
    Parameters
    ----------
    req : MiniHandshakeRequest
        ハンドシェイクリクエスト
    
    Returns
    -------
    MiniHandshakeResponse
        ハンドシェイクレスポンス（assigned_role, heartbeat_interval, router_rules）
    """
    try:
        now = datetime.datetime.now()
        now_iso = now.isoformat()
        
        # 既存のレコードがあるか確認
        is_new = req.mini_id not in mini_registry
        
        # role を決定
        role = _determine_role_from_abilities(req.abilities)
        
        # Mini レコードを作成/更新
        # 既存レコードがある場合はメトリクスを保持
        existing_record = mini_registry.get(req.mini_id, {})
        mini_record = {
            "mini_id": req.mini_id,
            "model": req.model,
            "abilities": req.abilities,
            "capabilities": req.abilities,  # 既存コードとの互換性のため
            "depth": req.depth if req.depth is not None else existing_record.get("depth"),  # STEP2: depth情報を保存（既存レコードから継承可能）
            "version": req.version,
            "heartbeat": req.heartbeat or 10,
            "endpoints": req.endpoints,
            "role": role,
            "status": "idle",
            "load": 0,
            "load_score": 0.0,
            "last_seen": now_iso,
            "registered_at": now_iso if is_new else existing_record.get("registered_at", now_iso),
            "last_heartbeat": None,
            "delay_sec": 0.0,
            "health": "unknown",
            "cpu": 0.0,
            "memory": 0.0,
            # クラスタ対応: メトリクスフィールド
            "success_count": existing_record.get("success_count", 0),
            "error_count": existing_record.get("error_count", 0),
            "total_latency_ms": existing_record.get("total_latency_ms", 0.0),
            "task_count": existing_record.get("task_count", 0),
            "avg_latency_ms": existing_record.get("avg_latency_ms", 0.0),
            "score": existing_record.get("score", 0.0),
        }
        
        # endpoints から host と port を抽出（既存コードとの互換性のため）
        if req.endpoints:
            # 最初のエンドポイントから host と port を抽出
            first_endpoint = list(req.endpoints.values())[0]
            try:
                from urllib.parse import urlparse
                parsed = urlparse(first_endpoint)
                mini_record["host"] = parsed.hostname or "127.0.0.1"
                mini_record["port"] = parsed.port or 8001
            except Exception:
                mini_record["host"] = "127.0.0.1"
                mini_record["port"] = 8001
        else:
            mini_record["host"] = "127.0.0.1"
            mini_record["port"] = 8001
        
        # レジストリに登録/更新
        mini_registry[req.mini_id] = mini_record
        
        # router_rules を決定
        router_rules = []
        if "clarify" in req.abilities:
            router_rules.append("prefer_if_missing_info")
        if "commit" in req.abilities:
            router_rules.append("prefer_for_execution")
        
        return MiniHandshakeResponse(
            status="ok",
            assigned_role=role,
            heartbeat_interval=req.heartbeat or 10,
            router_rules=router_rules
        )
    
    except Exception as e:
        return {
            "status": "error",
            "assigned_role": "unknown",
            "heartbeat_interval": 10,
            "router_rules": [],
            "error": str(e)
        }

# ============================================================
# 5-2. POST /api/minis/register —— Mini の登録（既存、互換性のため維持）
# ============================================================
@app.post("/api/minis/register")
async def api_mini_register(req: MiniRegisterRequest):
    try:
        # Mini情報を登録（重複の場合は上書き）
        now_iso = datetime.datetime.now().isoformat()
        mini_info = {
            "mini_id": req.mini_id,
            "host": req.host,
            "port": req.port,
            "capabilities": req.capabilities,
            "registered_at": now_iso,
            "last_heartbeat": None,
            "last_seen": None,
            "delay_sec": 0.0,
            "health": "unknown",
            "load_score": 0.0,
            "cpu": 0.0,
            "memory": 0.0,
        }
        mini_registry[req.mini_id] = mini_info
        
        return {
            "status": "ok",
            "msg": f"Mini '{req.mini_id}' registered successfully",
            "mini_info": mini_info
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 13. POST /api/minis/register-deepseek-worker —— DeepSeek Worker Mini の登録
# ============================================================
@app.post("/api/minis/register-deepseek-worker")
async def api_register_deepseek_worker(req: DeepSeekWorkerRegisterRequest):
    """DeepSeek Worker Miniを登録"""
    try:
        # Mini情報を登録（重複の場合は上書き）
        now_iso = datetime.datetime.now().isoformat()
        
        # デフォルトスキル値
        default_skills = {
            "summarize": 0.35,
            "rewrite": 0.30,
            "generate": 0.25,
            "fix": 0.20,
            "markdown": 0.25,
            "json": 0.20,
            "code_fix": 0.15,
        }
        
        # スキル値をマージ（リクエストのスキルが優先）
        skills = {**default_skills, **req.skills}
        
        mini_info = {
            "mini_id": req.mini_id,
            "host": req.host,
            "port": req.port,
            "capabilities": ["heartbeat", "monitor", "task", "commit"],
            "registered_at": now_iso,
            "last_heartbeat": None,
            "last_seen": None,
            "delay_sec": 0.0,
            "health": "active" if req.health > 0.5 else "unknown",
            "load_score": 0.0,
            "cpu": 0.0,
            "memory": 0.0,
            "type": "deepseek_worker",
            "model_path": req.model_path,
            "skills": skills,
            "experience": req.experience,
            "health_score": req.health,
        }
        mini_registry[req.mini_id] = mini_info
        
        return {
            "status": "ok",
            "msg": f"DeepSeek Worker Mini '{req.mini_id}' registered successfully",
            "mini_info": mini_info
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 14. POST /api/minis/register-auto-coding —— AutoCoding Mini の登録
# ============================================================
@app.post("/api/minis/register-auto-coding")
async def api_register_auto_coding(req: AutoCodingMiniRegisterRequest):
    """AutoCoding Miniを登録"""
    try:
        # Mini情報を登録（重複の場合は上書き）
        now_iso = datetime.datetime.now().isoformat()
        
        # デフォルトスキル値
        default_skills = {
            "code_patch": 0.40,
            "code_fix": 0.35,
            "code_add": 0.30,
            "code_refactor": 0.25,
        }
        
        # スキル値をマージ（リクエストのスキルが優先）
        skills = {**default_skills, **req.skills}
        
        mini_info = {
            "mini_id": req.mini_id,
            "host": req.host,
            "port": req.port,
            "capabilities": ["heartbeat", "monitor", "task", "code_diff"],
            "registered_at": now_iso,
            "last_heartbeat": None,
            "last_seen": None,
            "delay_sec": 0.0,
            "health": "active" if req.health > 0.5 else "unknown",
            "load_score": 0.0,
            "cpu": 0.0,
            "memory": 0.0,
            "type": "auto_coding",
            "model": req.model,
            "skills": skills,
            "experience": req.experience,
            "health_score": req.health,
        }
        mini_registry[req.mini_id] = mini_info
        
        return {
            "status": "ok",
            "msg": f"AutoCoding Mini '{req.mini_id}' registered successfully",
            "mini_info": mini_info
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 6. GET /api/minis/list —— 登録済みMini一覧
# ============================================================
def _calculate_mini_health_if_needed(mini_id: str):
    """必要に応じてMiniの健康状態を再計算（heartbeatが古い場合）"""
    if mini_id not in mini_registry:
        return
    
    mini_info = mini_registry[mini_id]
    last_heartbeat_str = mini_info.get("last_heartbeat")
    
    if last_heartbeat_str:
        try:
            last_heartbeat = datetime.datetime.fromisoformat(last_heartbeat_str)
            now = datetime.datetime.now()
            delay_sec = (now - last_heartbeat).total_seconds()
            mini_info["delay_sec"] = round(delay_sec, 2)
            mini_info["health"] = calculate_health_status(delay_sec)
        except Exception:
            mini_info["delay_sec"] = 999.0
            mini_info["health"] = "dead"
    else:
        mini_info["delay_sec"] = 999.0
        mini_info["health"] = "unknown"


@app.get("/api/minis/list")
async def api_mini_list():
    """
    登録済みMini一覧を取得（healthとscoreを含む）
    
    新しいハンドシェイク形式のレコードも含めて返します。
    """
    try:
        # 各Miniの健康状態を再計算
        for mini_id in mini_registry.keys():
            _calculate_mini_health_if_needed(mini_id)
        
        # レスポンス用に整形（新しい形式に合わせる）
        minis_dict = {}
        for mini_id, mini_info in mini_registry.items():
            # ELOレーティングを取得
            elo_rating = get_elo_rating(mini_id)
            
            # 相性マップを取得（このMiniと他のMiniとの相性）
            synergy_map = {}
            if mini_id in pair_synergy_map:
                for other_mini_id, synergy_data in pair_synergy_map[mini_id].items():
                    if isinstance(synergy_data, dict):
                        synergy_map[other_mini_id] = synergy_data.get("success_rate", 0.5)
                    else:
                        synergy_map[other_mini_id] = synergy_data
            
            minis_dict[mini_id] = {
                "mini_id": mini_info.get("mini_id", mini_id),
                "role": mini_info.get("role", "general_mini"),
                "status": mini_info.get("status", "idle"),
                "load": mini_info.get("load", 0),
                "load_score": mini_info.get("load_score", 0.0),
                "abilities": mini_info.get("abilities", mini_info.get("capabilities", [])),
                "capabilities": mini_info.get("capabilities", mini_info.get("abilities", [])),
                "version": mini_info.get("version"),
                "model": mini_info.get("model"),
                "endpoints": mini_info.get("endpoints", {}),
                "last_seen": mini_info.get("last_seen"),
                "health": mini_info.get("health", "unknown"),
                "delay_sec": mini_info.get("delay_sec", 0.0),
                "host": mini_info.get("host", "127.0.0.1"),
                "port": mini_info.get("port", 8001),
                "cpu": mini_info.get("cpu", 0.0),
                "memory": mini_info.get("memory", 0.0),
                "elo": elo_rating,  # ELOレーティングを追加
                "synergy": synergy_map,  # 相性マップを追加
            }
        
        return {
            "status": "ok",
            "count": len(minis_dict),
            "minis": minis_dict
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 6-2. GET /commander/minis/status —— Commander 用 Mini 状態取得
# ============================================================
def _check_mini_liveness(mini_info: dict) -> str:
    """
    Mini の last_seen から死活判定を行い、status を返す
    
    Parameters
    ----------
    mini_info : dict
        Mini 情報
    
    Returns
    -------
    str
        判定された status（"idle", "busy", "error"）
    """
    last_seen_str = mini_info.get("last_seen")
    if not last_seen_str:
        return "error"
    
    try:
        # ISO形式の文字列をパース
        # "Z" を "+00:00" に置換してからパース
        normalized_str = last_seen_str.replace("Z", "+00:00")
        
        # fromisoformat でパース
        last_seen = datetime.datetime.fromisoformat(normalized_str)
        
        # タイムゾーン情報がない場合は UTC として扱う
        if last_seen.tzinfo is None:
            # タイムゾーン情報がない場合は naive datetime として扱い、
            # 現在時刻も naive で比較
            now = datetime.datetime.now()
            elapsed_seconds = (now - last_seen).total_seconds()
        else:
            # タイムゾーン情報がある場合は UTC に統一して比較
            if last_seen.tzinfo != datetime.timezone.utc:
                last_seen = last_seen.astimezone(datetime.timezone.utc)
            now = datetime.datetime.now(datetime.timezone.utc)
            elapsed_seconds = (now - last_seen).total_seconds()
        
        # 30秒以上更新されていない場合は error 扱い
        if elapsed_seconds > 30:
            return "error"
        
        # error → idle 復帰ロジック: last_seen が更新されていれば復帰と判断
        original_status = mini_info.get("status", "unknown")
        
        # 元のstatusがerrorでも、last_seenが更新されていれば復帰したと判断してidleに
        if original_status == "error" and elapsed_seconds <= 10:
            return "idle"
        
        if original_status == "unknown":
            return "error"
        return original_status
    
    except Exception:
        return "error"


@app.get("/commander/minis/status")
async def commander_minis_status():
    """
    Commander 用 Mini 状態取得エンドポイント
    
    Mini Registry に登録されている全ての Mini の状態を
    Commander 向けに整形して返します。
    
    Returns
    -------
    dict
        Commander 用 Mini 状態レスポンス
        - status: "ok" | "error"
        - total: int (全Mini数)
        - available: int (idle のMini数)
        - busy: int (busy のMini数)
        - error: int (error/unknown のMini数)
        - minis: List[dict] (Mini情報のリスト)
    """
    try:
        # 各Miniの健康状態を再計算
        for mini_id in mini_registry.keys():
            _calculate_mini_health_if_needed(mini_id)
        
        # Commander 用に整形
        minis_list = []
        status_counts = {
            "idle": 0,
            "busy": 0,
            "error": 0,
            "unknown": 0
        }
        
        for mini_id, mini_info in mini_registry.items():
            # 死活判定（last_seen から）
            effective_status = _check_mini_liveness(mini_info)
            
            # カウント
            if effective_status == "idle":
                status_counts["idle"] += 1
            elif effective_status == "busy":
                status_counts["busy"] += 1
            else:
                status_counts["error"] += 1
            
            # Mini 情報を整形
            mini_data = {
                "mini_id": mini_info.get("mini_id", mini_id),
                "role": mini_info.get("role", "general_mini"),
                "depth": mini_info.get("depth"),  # depth情報を追加（Commanderがdepth=0で検索するため必須）
                "abilities": mini_info.get("abilities", mini_info.get("capabilities", [])),
                "status": effective_status,  # 死活判定後の status
                "load": mini_info.get("load", 0),
                "version": mini_info.get("version"),
                "model": mini_info.get("model"),
                "endpoints": mini_info.get("endpoints", {}),
                "last_seen": mini_info.get("last_seen"),
                # クラスタ対応: スコアとメトリクス
                "score": mini_info.get("score", 0.0),
                "avg_latency_ms": mini_info.get("avg_latency_ms", 0.0),
                "task_count": mini_info.get("task_count", 0),
            }
            
            minis_list.append(mini_data)
        
        # レスポンスを構築
        total = len(minis_list)
        available = status_counts["idle"]
        busy = status_counts["busy"]
        error = status_counts["error"] + status_counts["unknown"]
        
        return {
            "status": "ok",
            "total": total,
            "available": available,
            "busy": busy,
            "error": error,
            "minis": minis_list
        }
    
    except Exception as e:
        return {
            "status": "error",
            "total": 0,
            "available": 0,
            "busy": 0,
            "error": 0,
            "minis": [],
            "error_message": str(e)
        }

# ============================================================
# 7. GET /api/minis/logs —— Mini心拍ログ取得
# ============================================================
def calculate_health_status(delay_sec: float) -> str:
    """経過秒数から健康状態を判定"""
    if delay_sec <= 5:
        return "active"
    elif delay_sec <= 15:
        return "slow"
    else:
        return "dead"


def calculate_load_score(cpu: float, memory: float) -> float:
    """CPUとメモリから負荷スコアを計算"""
    # cpu/memoryは0～100のパーセント値
    score = cpu * 0.7 + memory * 0.3
    return round(score, 2)


def update_mini_health_and_score(mini_id: str, heartbeat_data: dict):
    """Miniの健康状態と負荷スコアを更新"""
    if mini_id not in mini_registry:
        return
    
    now = datetime.datetime.now()
    now_iso = now.isoformat()
    
    # 最終心拍時刻を更新
    mini_registry[mini_id]["last_heartbeat"] = now_iso
    mini_registry[mini_id]["last_seen"] = now_iso
    
    # CPU/メモリを取得（heartbeat_data["data"]から）
    data = heartbeat_data.get("data", {})
    cpu = data.get("cpu", 0.0)
    memory = data.get("memory", 0.0)
    
    # 負荷スコアを計算して保存
    load_score = calculate_load_score(cpu, memory)
    mini_registry[mini_id]["load_score"] = load_score
    
    # CPU/メモリを直接保存（APIレスポンス用）
    mini_registry[mini_id]["cpu"] = cpu
    mini_registry[mini_id]["memory"] = memory


def _save_mini_heartbeat(mini_id: str, heartbeat_data: dict):
    """Miniの心拍ログをファイルに保存し、健康状態と負荷スコアを更新"""
    try:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        
        entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "mini_id": mini_id,
            **heartbeat_data
        }
        
        with MINI_HEARTBEATS_FILE.open("a", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
            f.write("\n")
        
        # 健康状態と負荷スコアを更新
        update_mini_health_and_score(mini_id, heartbeat_data)
        
        # heartbeatを受信した時点ではdelay_secは0（即座に応答）
        if mini_id in mini_registry:
            mini_registry[mini_id]["delay_sec"] = 0.0
            mini_registry[mini_id]["health"] = "active"
    except Exception as e:
        print(f"[hub_api] WARNING: Failed to save heartbeat for {mini_id}: {e}")

@app.get("/api/minis/logs")
async def api_mini_logs(limit: int = 100):
    """Miniの心拍ログを取得（最新limit件）"""
    try:
        if not MINI_HEARTBEATS_FILE.exists():
            return {
                "status": "ok",
                "count": 0,
                "logs": [],
                "msg": "No heartbeat logs found yet"
            }
        
        lines = MINI_HEARTBEATS_FILE.read_text(encoding="utf-8").strip().split("\n")
        records = [json.loads(l) for l in lines if l.strip()]
        
        # 最新limit件を返す
        recent_logs = records[-limit:] if len(records) > limit else records
        
        return {
            "status": "ok",
            "count": len(recent_logs),
            "total": len(records),
            "logs": recent_logs
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 8. POST /api/minis/heartbeat —— Mini心拍受信（内部用）
# ============================================================
class HeartbeatRequest(BaseModel):
    mini_id: str
    status: str = "active"
    data: dict = {}

@app.post("/api/minis/heartbeat")
async def api_mini_heartbeat(req: HeartbeatRequest):
    """Miniからの心拍を受信してログに保存し、健康状態と負荷スコアを更新"""
    try:
        # Miniが登録されているか確認
        if req.mini_id not in mini_registry:
            return {
                "status": "error",
                "msg": f"Mini '{req.mini_id}' is not registered. Please register first."
            }
        
        heartbeat_data = {
            "status": req.status,
            "data": req.data
        }
        
        # 心拍を保存し、健康状態と負荷スコアを更新
        _save_mini_heartbeat(req.mini_id, heartbeat_data)
        
        return {
            "status": "ok",
            "msg": f"Heartbeat received from '{req.mini_id}'",
            "timestamp": datetime.datetime.now().isoformat()
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 9. GET /api/minis/health —— Mini健康状態一覧
# ============================================================
@app.get("/api/minis/health")
async def api_mini_health():
    """Miniの健康状態と負荷スコアを含む詳細情報を取得"""
    try:
        # 各Miniの健康状態を再計算
        for mini_id in mini_registry.keys():
            _calculate_mini_health_if_needed(mini_id)
        
        # レスポンス用に整形
        minis_info = {}
        for mini_id, mini_info in mini_registry.items():
            minis_info[mini_id] = {
                "mini_id": mini_info.get("mini_id"),
                "health": mini_info.get("health", "unknown"),
                "delay_sec": mini_info.get("delay_sec", 0.0),
                "cpu": mini_info.get("cpu", 0.0),
                "memory": mini_info.get("memory", 0.0),
                "load_score": mini_info.get("load_score", 0.0),
                "last_seen": mini_info.get("last_seen"),
                "capabilities": mini_info.get("capabilities", []),
                "host": mini_info.get("host"),
                "task_port": mini_info.get("port"),
                "type": mini_info.get("type", "standard"),
                "skills": mini_info.get("skills", {}),
                "experience": mini_info.get("experience", 0.0),
            }
        
        return {
            "status": "ok",
            "count": len(minis_info),
            "minis": minis_info
        }
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 10. POST /api/minis/task —— Miniにタスクを送信（指定Mini）
# ============================================================
@app.post("/api/minis/task")
async def api_mini_task(req: MiniTaskRequest):
    """指定されたMiniにタスクを送信して実行"""
    try:
        # Miniが登録されているか確認
        if req.mini_id not in mini_registry:
            return {
                "status": "error",
                "msg": f"Mini '{req.mini_id}' is not registered. Please register first."
            }
        
        mini_info = mini_registry[req.mini_id]
        host = mini_info.get("host", "127.0.0.1")
        port = mini_info.get("port")
        
        if not port:
            return {
                "status": "error",
                "msg": f"Mini '{req.mini_id}' does not have a task port configured."
            }
        
        # Miniの/task/executeエンドポイントにPOST
        mini_task_url = f"http://{host}:{port}/task/execute"
        payload = {
            "task": req.task,
            "params": req.params
        }
        
        try:
            response = requests.post(mini_task_url, json=payload, timeout=10)
            response.raise_for_status()
            result = response.json()
            return result
        except requests.exceptions.RequestException as e:
            return {
                "status": "error",
                "msg": f"Failed to communicate with Mini '{req.mini_id}': {e}"
            }
            
    except Exception as e:
        return {"status": "error", "msg": str(e)}

# ============================================================
# 11. POST /api/minis/dispatch —— 最適なMiniに自動タスク転送
# ============================================================
def apply_pheromone_decay():
    """
    フェロモン蒸発（decay）を適用
    
    Routerの基礎代謝として、古い成功データを自然に薄める
    これにより、昔強かったMiniの呪縛から開放され、新しいMiniやScout Miniの提案が浮上しやすくなる
    """
    global last_decay_time, pheromone_table
    
    current_time = time.time()
    
    # decay_interval経過している場合のみdecayを適用
    if current_time - last_decay_time >= decay_interval:
        for mini_id in pheromone_table:
            pheromone_table[mini_id] *= pheromone_decay_rate
        
        last_decay_time = current_time


def update_pheromone_table(mini_id: str, pheromone_weight: float):
    """
    フェロモンテーブルを更新
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    pheromone_weight : float
        フェロモン重み
    """
    # 既存の値に加算（decay後の値に加算）
    if mini_id in pheromone_table:
        pheromone_table[mini_id] += pheromone_weight
    else:
        pheromone_table[mini_id] = pheromone_weight


def calculate_pheromone_weight(success_rate: float, latency_ms: float, recent_stability: float) -> float:
    """
    フェロモン形式の重み付けを計算
    
    式: routing_weight = (success_rate^2 / latency) × recent_stability
    
    Parameters
    ----------
    success_rate : float
        成功率（0.0-1.0）
    latency_ms : float
        レイテンシ（ミリ秒）
    recent_stability : float
        直近の安定性（0.0-1.0）
    
    Returns
    -------
    float
        フェロモン重み
    """
    if latency_ms <= 0:
        latency_ms = 1.0  # ゼロ除算防止
    
    # success_rate^2 / latency の部分
    speed_factor = (success_rate ** 2) / latency_ms
    
    # recent_stability を掛ける
    pheromone_weight = speed_factor * recent_stability
    
    return pheromone_weight


def get_mini_success_rate(mini_id: str, window_size: int = 20) -> float:
    """
    Miniの成功率を計算（直近window_size件のdispatch_logから）
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    window_size : int
        計算対象のログ件数
    
    Returns
    -------
    float
        成功率（0.0-1.0）
    """
    try:
        if not DISPATCH_LOG_FILE.exists():
            return 0.5  # デフォルト値
        
        lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
        records = [json.loads(l) for l in lines if l.strip()]
        
        # 該当Miniのログを抽出
        mini_logs = [r for r in records if r.get("mini_id") == mini_id]
        
        if not mini_logs:
            return 0.5  # デフォルト値
        
        # 最新window_size件を取得
        recent_logs = mini_logs[-window_size:]
        
        # 成功数をカウント
        success_count = sum(1 for log in recent_logs 
                          if log.get("result", {}).get("status") == "ok")
        
        success_rate = success_count / len(recent_logs) if recent_logs else 0.5
        return success_rate
    except Exception:
        return 0.5  # エラー時はデフォルト値


def get_mini_operation_affinity(mini_id: str, operation: str, window_size: int = 20) -> float:
    """
    Miniのタスク適性スコアを計算（operation別の成功率）
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    operation : str
        タスク種別（"summarize", "generate", "translate" など）
    window_size : int
        計算対象のログ件数
    
    Returns
    -------
    float
        タスク適性スコア（0.0-1.0）
    """
    try:
        if not DISPATCH_LOG_FILE.exists():
            return 0.5  # デフォルト値
        
        lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
        records = [json.loads(l) for l in lines if l.strip()]
        
        # 該当Miniかつ該当operationのログを抽出
        operation_logs = [
            r for r in records
            if r.get("mini_id") == mini_id and
            (r.get("task") == operation or r.get("params", {}).get("operation") == operation)
        ]
        
        if not operation_logs:
            return 0.5  # デフォルト値
        
        # 最新window_size件を取得
        recent_logs = operation_logs[-window_size:]
        
        # 成功数をカウント
        success_count = sum(
            1 for log in recent_logs
            if log.get("result", {}).get("status") == "ok"
        )
        
        success_rate = success_count / len(recent_logs) if recent_logs else 0.5
        return success_rate
    except Exception:
        return 0.5  # エラー時はデフォルト値


def get_mini_length_affinity(mini_id: str, text_length: int, mini_info: dict) -> float:
    """
    Miniの長さ適性スコアを計算
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    text_length : int
        テキスト長（文字数 or トークン数）
    mini_info : dict
        Mini情報
    
    Returns
    -------
    float
        長さ適性スコア（0.0-1.0）
    """
    try:
        # メタ情報から長さ適性を取得
        if GENERATION_MANAGER_AVAILABLE:
            try:
                generation_manager = get_generation_manager()
                meta = generation_manager.load_meta(mini_id)
                
                # メタ情報に長さ適性が保存されている場合
                if hasattr(meta, 'short_bias') and hasattr(meta, 'long_bias'):
                    if text_length < 500:
                        return meta.short_bias
                    else:
                        return meta.long_bias
            except Exception:
                pass
        
        # デフォルト: レイテンシから推定
        delay_sec = mini_info.get("delay_sec", 5.0)
        avg_latency = delay_sec * 1000
        
        # 短文（<500）の場合は低レイテンシMiniが有利
        # 長文（>=500）の場合は安定性重視
        if text_length < 500:
            # 低レイテンシほど高スコア
            length_affinity = 1.0 / (avg_latency / 1000.0 + 0.1)
            length_affinity = min(1.0, length_affinity)
        else:
            # 長文の場合は安定性重視（レイテンシが高くても許容）
            if avg_latency < 3000:
                length_affinity = 0.8
            elif avg_latency < 5000:
                length_affinity = 0.6
            else:
                length_affinity = 0.4
        
        return length_affinity
    except Exception:
        return 0.5  # デフォルト値


def get_recent_operation_errors(mini_id: str, operation: str, window_size: int = 5) -> int:
    """
    直近のoperation別エラー数を取得
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    operation : str
        タスク種別
    window_size : int
        チェック対象のログ件数
    
    Returns
    -------
    int
        エラー数
    """
    try:
        if not DISPATCH_LOG_FILE.exists():
            return 0
        
        lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
        records = [json.loads(l) for l in lines if l.strip()]
        
        # 該当Miniかつ該当operationのログを抽出
        operation_logs = [
            r for r in records
            if r.get("mini_id") == mini_id and
            (r.get("task") == operation or r.get("params", {}).get("operation") == operation)
        ]
        
        # 最新window_size件を取得
        recent_logs = operation_logs[-window_size:]
        
        # エラー数をカウント
        error_count = sum(
            1 for log in recent_logs
            if log.get("result", {}).get("status") != "ok"
        )
        
        return error_count
    except Exception:
        return 0


def calculate_context_score(
    mini_id: str,
    mini_info: dict,
    operation: Optional[str] = None,
    text_length: Optional[int] = None,
) -> float:
    """
    コンテキストスコアを計算
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    mini_info : dict
        Mini情報
    operation : Optional[str]
        タスク種別
    text_length : Optional[int]
        テキスト長
    
    Returns
    -------
    float
        コンテキストスコア
    """
    # フェロモン重みを計算
    latency_ms = mini_info.get("delay_sec", 5.0) * 1000
    success_rate = get_mini_success_rate(mini_id)
    recent_stability = get_mini_recent_stability(mini_id, mini_info)
    
    # 変異パラメータを考慮
    variation_params = mini_info.get("variation_params", {})
    heuristic_weight = variation_params.get("heuristic_weight", 1.0)
    adjusted_latency_ms = latency_ms / heuristic_weight
    
    pheromone_weight = calculate_pheromone_weight(
        success_rate, adjusted_latency_ms, recent_stability
    )
    
    # フェロモンテーブルから過去の重みを取得
    historical_pheromone = pheromone_table.get(mini_id, 0.0)
    combined_pheromone_weight = pheromone_weight * 0.7 + historical_pheromone * 0.3
    
    # Fitnessを取得（世代管理が有効な場合）
    fitness = 0.5  # デフォルト値
    if GENERATION_MANAGER_AVAILABLE:
        try:
            generation_manager = get_generation_manager()
            meta = generation_manager.load_meta(mini_id)
            fitness = meta.fitness
        except Exception:
            pass
    
    # タスク適性スコア
    op_affinity = 0.5  # デフォルト値
    if operation:
        op_affinity = get_mini_operation_affinity(mini_id, operation)
    
    # 長さ適性スコア
    length_affinity = 0.5  # デフォルト値
    if text_length is not None:
        length_affinity = get_mini_length_affinity(mini_id, text_length, mini_info)
    
    # 負荷ペナルティを計算（負荷ベースRouter）
    load_penalty = 0.0
    fatigue_penalty = 0.0
    MAX_LOAD = 20  # 60秒で20 dispatch = 最大負荷
    if GENERATION_MANAGER_AVAILABLE:
        try:
            generation_manager = get_generation_manager()
            meta = generation_manager.load_meta(mini_id)
            load = meta.recent_dispatch_count
            load_penalty = min(1.0, load / MAX_LOAD)  # 0.0-1.0の範囲に正規化
            
            # 疲労ペナルティを計算（Soft Load Health）
            fatigue_penalty = meta.fatigue  # 0.0-1.0の範囲
        except Exception:
            pass
    
    # 合成スコア（負荷ペナルティと疲労ペナルティを適用）
    base_score = (
        combined_pheromone_weight * 0.4 +
        fitness * 0.3 +
        op_affinity * 0.2 +
        length_affinity * 0.1
    )
    
    # 負荷ペナルティと疲労ペナルティを適用（最大40%の減点）
    # 負荷ペナルティ: 最大30%、疲労ペナルティ: 最大10%
    context_score = base_score * (1.0 - 0.3 * load_penalty - 0.1 * fatigue_penalty)
    
    return context_score


def get_mini_recent_stability(mini_id: str, mini_info: dict) -> float:
    """
    Miniの直近の安定性を計算
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    mini_info : dict
        Mini情報
    
    Returns
    -------
    float
        安定性（0.0-1.0）
    """
    try:
        # 健康状態から安定性を計算
        health = mini_info.get("health", "unknown")
        if health == "active":
            base_stability = 0.9
        elif health == "slow":
            base_stability = 0.6
        else:
            base_stability = 0.3
        
        # delay_secから安定性を調整
        delay_sec = mini_info.get("delay_sec", 10.0)
        if delay_sec < 1.0:
            delay_factor = 1.0
        elif delay_sec < 5.0:
            delay_factor = 0.8
        else:
            delay_factor = 0.5
        
        stability = base_stability * delay_factor
        return min(1.0, max(0.0, stability))
    except Exception:
        return 0.5  # デフォルト値


def select_best_mini(
    operation: Optional[str] = None,
    text_length: Optional[int] = None,
    context: Optional[Dict[str, Any]] = None,
):
    """
    最も健康で負荷が低いMiniを選択（コンテキスト対応Router）
    
    フェロモン重み付け＋適応度＋タスク適性＋長さ適性を統合して選択
    
    Parameters
    ----------
    operation : Optional[str]
        タスク種別（"summarize", "generate", "translate" など）
    text_length : Optional[int]
        テキスト長（文字数 or トークン数）
    context : Optional[Dict[str, Any]]
        追加のコンテキスト情報
    
    Returns
    -------
    Tuple[str, dict] or None
        (mini_id, mini_info) または None
    """
    global last_selected_mini_id  # global宣言を関数の最初に配置
    
    # フェロモン蒸発を適用（Routerの基礎代謝）
    apply_pheromone_decay()
    
    # 健康状態を再計算
    for mini_id in mini_registry.keys():
        _calculate_mini_health_if_needed(mini_id)
    
    # 候補を絞り込む
    candidates = []
    for mini_id, mini_info in mini_registry.items():
        health = mini_info.get("health", "unknown")
        delay_sec = mini_info.get("delay_sec", 999.0)
        last_seen = mini_info.get("last_seen")
        
        # 条件チェック
        if health in ["active", "slow"] and delay_sec <= 10.0 and last_seen:
            # Cooldownチェック（負荷ベースRouter）
            in_cooldown = False
            if GENERATION_MANAGER_AVAILABLE:
                try:
                    generation_manager = get_generation_manager()
                    meta = generation_manager.load_meta(mini_id)
                    current_time = time.time()
                    if meta.cooldown_until_ts > current_time:
                        in_cooldown = True
                except Exception:
                    pass
            
            # Cooldown中のMiniは候補から除外
            if in_cooldown:
                continue
            
            # 変異を適用（ランダム変異シード注入）
            if VARIATION_MANAGER_AVAILABLE:
                try:
                    variation_manager = get_variation_manager()
                    mini_info = variation_manager.apply_variations_to_mini(mini_id, mini_info)
                except Exception:
                    pass  # 変異適用に失敗しても続行
            
            # コンテキストスコアを計算
            context_score = calculate_context_score(
                mini_id, mini_info, operation, text_length
            )
            
            # ペア相性スコアを取得（前回選択したMiniとの相性）
            pair_synergy_score = 0.5  # デフォルト値
            if last_selected_mini_id and last_selected_mini_id != mini_id:
                pair_synergy_score = get_pair_synergy_score(last_selected_mini_id, mini_id)
            
            # ELOレートを取得して正規化（1000-2000の範囲を0.0-1.0に正規化）
            elo_rating = get_elo_rating(mini_id)
            elo_normalized = (elo_rating - 1000.0) / 1000.0  # 1000→0.0, 2000→1.0
            elo_normalized = max(0.0, min(1.0, elo_normalized))  # 0.0-1.0にクランプ
            
            # ペア相性ボーナスを適用（相性が良い場合はスコアを上げる）
            # 相性スコアが0.5以上の場合、最大10%のボーナス
            synergy_bonus = (pair_synergy_score - 0.5) * 0.2  # -0.1 〜 +0.1
            
            # ELOレートボーナスを適用（ELOが高い場合はスコアを上げる）
            # ELOレートが高い場合、最大15%のボーナス
            elo_bonus = (elo_normalized - 0.5) * 0.3  # -0.15 〜 +0.15
            
            # コンテキストスコアにペア相性とELOレートを組み込む
            context_score_with_synergy = context_score * (1.0 + synergy_bonus + elo_bonus)
            
            # フェロモンテーブルを更新
            latency_ms = delay_sec * 1000
            success_rate = get_mini_success_rate(mini_id)
            recent_stability = get_mini_recent_stability(mini_id, mini_info)
            variation_params = mini_info.get("variation_params", {})
            heuristic_weight = variation_params.get("heuristic_weight", 1.0)
            adjusted_latency_ms = latency_ms / heuristic_weight
            current_pheromone_weight = calculate_pheromone_weight(
                success_rate, adjusted_latency_ms, recent_stability
            )
            update_pheromone_table(mini_id, current_pheromone_weight)
            
            # 従来のload_scoreも考慮
            load_score = mini_info.get("load_score", 999.0)
            
            # コンテキストスコア（ペア相性込み）が高いほど優先（負の値でソートするため）
            combined_score = -context_score_with_synergy * 1000 + load_score
            
            candidates.append((mini_id, mini_info, combined_score, context_score_with_synergy, pair_synergy_score))
    
    if not candidates:
        return None
    
    # combined_scoreでソート（小さい順 = コンテキストスコアが高い順）
    candidates.sort(key=lambda x: x[2])
    
    # 上位候補を取得
    top_candidates = candidates[:min(5, len(candidates))]
    
    # エラー履歴をチェック（同じoperationで連続エラーしている場合は除外）
    if operation:
        filtered_candidates = []
        for candidate in top_candidates:
            mini_id = candidate[0]
            error_count = get_recent_operation_errors(mini_id, operation, window_size=3)
            # 直近3件で2件以上エラーしている場合は除外
            if error_count < 2:
                filtered_candidates.append(candidate)
        
        if filtered_candidates:
            top_candidates = filtered_candidates
    
    # 上位3件から重み付けランダム選択
    top_candidates = top_candidates[:min(3, len(top_candidates))]
    
    if not top_candidates:
        return None
    
    # コンテキストスコア（ペア相性込み）で重み付けランダム選択
    weights = [c[3] for c in top_candidates]  # context_score_with_synergy
    total_weight = sum(weights)
    if total_weight > 0:
        r = random.uniform(0, total_weight)
        cumulative = 0
        for i, weight in enumerate(weights):
            cumulative += weight
            if r <= cumulative:
                selected = top_candidates[i]
                # 選択したMini IDを記録（次回のペア相性計算用）
                last_selected_mini_id = selected[0]
                return selected[0], selected[1]  # mini_id, mini_info
    
    # フォールバック: ランダム選択
    selected = random.choice(top_candidates)
    last_selected_mini_id = selected[0]
    return selected[0], selected[1]  # mini_id, mini_info


def update_mini_load(mini_id: str, latency_ms: float = 0.0):
    """
    Miniの負荷情報を更新（負荷ベースRouter用）
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    latency_ms : float
        レイテンシ（ms）
    """
    if not GENERATION_MANAGER_AVAILABLE:
        return
    
    try:
        generation_manager = get_generation_manager()
        meta = generation_manager.load_meta(mini_id)
        
        current_time = time.time()
        window_seconds = 60  # 60秒ウィンドウ
        
        # 直近60秒のdispatchログを取得
        dispatch_logs = []
        try:
            if DISPATCH_LOG_FILE.exists():
                lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
                all_logs = [json.loads(l) for l in lines if l.strip()]
                
                # 該当Miniかつ直近60秒のログを抽出
                for log in all_logs:
                    if log.get("mini_id") == mini_id:
                        log_time = datetime.datetime.fromisoformat(
                            log.get("timestamp", datetime.datetime.now().isoformat())
                        ).timestamp()
                        if current_time - log_time <= window_seconds:
                            dispatch_logs.append(log)
        except Exception:
            pass
        
        # 負荷情報を更新
        meta.recent_dispatch_count = len(dispatch_logs)
        meta.dispatch_per_min = meta.recent_dispatch_count  # 60秒 = 1分として扱う
        
        # レイテンシスパイクを計算（直近の最大レイテンシ）
        if dispatch_logs:
            # ログからレイテンシを推定（実際のレイテンシが記録されていない場合はavg_latencyを使用）
            latencies = []
            for log in dispatch_logs:
                result = log.get("result", {})
                # レイテンシ情報があれば使用、なければavg_latencyを使用
                latency = result.get("latency_ms") or meta.avg_latency
                if latency > 0:
                    latencies.append(latency)
            
            if latencies:
                meta.recent_latency_spike = max(latencies)
            else:
                meta.recent_latency_spike = meta.avg_latency
        
        # 疲労度を更新（Soft Load Health）
        # dispatchが増えると疲労が増加
        fatigue_increase = 0.05  # 1回のdispatchで5%疲労増加
        meta.fatigue = min(1.0, meta.fatigue + fatigue_increase)
        
        # cooldown中は疲労が減少
        if meta.cooldown_until_ts > current_time:
            fatigue_decrease = 0.1  # cooldown中は10%疲労減少
            meta.fatigue = max(0.0, meta.fatigue - fatigue_decrease)
        else:
            # cooldown外でも時間経過で疲労が自然回復（1分あたり1%）
            time_since_update = current_time - meta.last_update_ts
            if time_since_update > 60:  # 1分以上経過
                fatigue_recovery = (time_since_update / 60.0) * 0.01  # 1分あたり1%回復
                meta.fatigue = max(0.0, meta.fatigue - fatigue_recovery)
        
        # 疲労度の変化を記録
        old_fatigue = meta.fatigue
        
        # 過負荷の場合はcooldownを設定
        MAX_LOAD = 20  # 60秒で20 dispatch = 最大負荷
        if meta.recent_dispatch_count > MAX_LOAD or meta.fatigue > 0.8:
            cooldown_seconds = 10  # 10秒のクールダウン
            meta.cooldown_until_ts = current_time + cooldown_seconds
            
            # 疲労によるcooldownを記録
            if meta.fatigue > 0.8:
                log_evolution_event(
                    event_type="fatigue",
                    mini_id=mini_id,
                    data={
                        "fatigue": meta.fatigue,
                        "cooldown_until": meta.cooldown_until_ts,
                        "reason": "high_fatigue",
                    }
                )
        
        # 疲労度が大きく変化した場合（0.2以上）はイベントを記録
        if abs(meta.fatigue - old_fatigue) >= 0.2:
            log_evolution_event(
                event_type="fatigue",
                mini_id=mini_id,
                data={
                    "old_fatigue": old_fatigue,
                    "new_fatigue": meta.fatigue,
                    "change": meta.fatigue - old_fatigue,
                    "recent_dispatch_count": meta.recent_dispatch_count,
                }
            )
        
        meta.last_update_ts = current_time
        generation_manager.save_meta(meta)
        
    except Exception as e:
        logger.warning(f"[hub_api] Failed to update mini load for {mini_id}: {e}")


def update_pair_synergy(previous_mini_id: Optional[str], current_mini_id: str, success: bool):
    """
    ペア相性マップを更新（Mini同士のシナジー分析）
    
    Parameters
    ----------
    previous_mini_id : Optional[str]
        前回実行したMini ID（Noneの場合は更新しない）
    current_mini_id : str
        今回実行したMini ID
    success : bool
        成功したかどうか
    """
    if not previous_mini_id or previous_mini_id == current_mini_id:
        return
    
    try:
        # ペア相性マップを初期化（必要に応じて）
        if previous_mini_id not in pair_synergy_map:
            pair_synergy_map[previous_mini_id] = {}
        if current_mini_id not in pair_synergy_map[previous_mini_id]:
            pair_synergy_map[previous_mini_id][current_mini_id] = {
                "success_count": 0,
                "total_count": 0,
                "success_rate": 0.5,  # デフォルト値
            }
        
        # 統計を更新
        pair_stats = pair_synergy_map[previous_mini_id][current_mini_id]
        pair_stats["total_count"] += 1
        if success:
            pair_stats["success_count"] += 1
        
        # 成功率を計算
        old_success_rate = pair_stats.get("success_rate", 0.5)
        pair_stats["success_rate"] = (
            pair_stats["success_count"] / pair_stats["total_count"]
            if pair_stats["total_count"] > 0
            else 0.5
        )
        
        # 相性が大きく変化した場合（0.1以上）はイベントを記録
        if abs(pair_stats["success_rate"] - old_success_rate) >= 0.1:
            log_evolution_event(
                event_type="synergy",
                mini_id=previous_mini_id,
                data={
                    "partner_mini_id": current_mini_id,
                    "success_rate": pair_stats["success_rate"],
                    "total_count": pair_stats["total_count"],
                    "change": pair_stats["success_rate"] - old_success_rate,
                }
            )
        
    except Exception as e:
        logger.warning(f"[hub_api] Failed to update pair synergy: {e}")


def get_elo_rating(mini_id: str) -> float:
    """
    MiniのELOレートを取得
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    
    Returns
    -------
    float
        ELOレート（デフォルト: 1000.0）
    """
    return elo_ratings.get(mini_id, 1000.0)


def calculate_expected_score(rating_a: float, rating_b: float) -> float:
    """
    期待スコアを計算（ELO式）
    
    Parameters
    ----------
    rating_a : float
        Mini Aのレート
    rating_b : float
        Mini Bのレート
    
    Returns
    -------
    float
        期待スコア（0.0-1.0）
    """
    return 1.0 / (1.0 + 10.0 ** ((rating_b - rating_a) / 400.0))


def update_elo_rating(mini_id: str, success: bool, opponent_rating: Optional[float] = None):
    """
    MiniのELOレートを更新
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    success : bool
        成功したかどうか（True: 1.0, False: 0.0）
    opponent_rating : Optional[float]
        対戦相手のレート（Noneの場合は平均レートを使用）
    """
    try:
        current_rating = get_elo_rating(mini_id)
        
        # 対戦相手のレートを決定
        if opponent_rating is None:
            # 全Miniの平均レートを使用
            if elo_ratings:
                opponent_rating = sum(elo_ratings.values()) / len(elo_ratings)
            else:
                opponent_rating = elo_default_rating
        
        # 期待スコアを計算
        expected_score = calculate_expected_score(current_rating, opponent_rating)
        
        # 実際のスコア
        actual_score = 1.0 if success else 0.0
        
        # ELOレートを更新
        rating_change = elo_k_factor * (actual_score - expected_score)
        new_rating = current_rating + rating_change
        
        elo_ratings[mini_id] = new_rating
        
        # ELOレートが大きく変化した場合（10以上）はイベントを記録
        if abs(rating_change) >= 10.0:
            log_evolution_event(
                event_type="elo",
                mini_id=mini_id,
                data={
                    "old_rating": current_rating,
                    "new_rating": new_rating,
                    "change": rating_change,
                    "success": success,
                    "opponent_rating": opponent_rating,
                }
            )
        
    except Exception as e:
        logger.warning(f"[hub_api] Failed to update ELO rating for {mini_id}: {e}")


def get_pair_synergy_score(mini_a_id: str, mini_b_id: str) -> float:
    """
    ペア相性スコアを取得
    
    Parameters
    ----------
    mini_a_id : str
        前回のMini ID
    mini_b_id : str
        今回のMini ID
    
    Returns
    -------
    float
        ペア相性スコア（0.0-1.0、デフォルト: 0.5）
    """
    try:
        if mini_a_id in pair_synergy_map and mini_b_id in pair_synergy_map[mini_a_id]:
            return pair_synergy_map[mini_a_id][mini_b_id]["success_rate"]
    except Exception:
        pass
    return 0.5  # デフォルト値


def analyze_pair_synergy_from_logs(window_seconds: float = 3600.0) -> Dict[str, Dict[str, Dict[str, float]]]:
    """
    Dispatchログからペア相性を分析
    
    Parameters
    ----------
    window_seconds : float
        分析対象の時間ウィンドウ（秒）
    
    Returns
    -------
    Dict[str, Dict[str, Dict[str, float]]]
        ペア相性マップ
    """
    try:
        current_time = time.time()
        synergy_map: Dict[str, Dict[str, Dict[str, float]]] = {}
        
        if not DISPATCH_LOG_FILE.exists():
            return synergy_map
        
        # Dispatchログを読み込む
        lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
        logs = [json.loads(l) for l in lines if l.strip()]
        
        # 時間ウィンドウでフィルタ
        recent_logs = [
            log for log in logs
            if current_time - datetime.datetime.fromisoformat(
                log.get("timestamp", datetime.datetime.now().isoformat())
            ).timestamp() <= window_seconds
        ]
        
        # 時系列でソート
        recent_logs.sort(key=lambda x: datetime.datetime.fromisoformat(
            x.get("timestamp", datetime.datetime.now().isoformat())
        ).timestamp())
        
        # 連続するMiniのペアを抽出
        for i in range(1, len(recent_logs)):
            prev_log = recent_logs[i - 1]
            curr_log = recent_logs[i]
            
            prev_mini_id = prev_log.get("mini_id")
            curr_mini_id = curr_log.get("mini_id")
            
            if not prev_mini_id or not curr_mini_id or prev_mini_id == curr_mini_id:
                continue
            
            # 成功判定
            prev_success = prev_log.get("result", {}).get("status") == "ok"
            curr_success = curr_log.get("result", {}).get("status") == "ok"
            
            # ペアの成功率を計算（両方が成功した場合に相性が良いと判断）
            pair_success = prev_success and curr_success
            
            # ペア相性マップを更新
            if prev_mini_id not in synergy_map:
                synergy_map[prev_mini_id] = {}
            if curr_mini_id not in synergy_map[prev_mini_id]:
                synergy_map[prev_mini_id][curr_mini_id] = {
                    "success_count": 0,
                    "total_count": 0,
                    "success_rate": 0.5,
                }
            
            pair_stats = synergy_map[prev_mini_id][curr_mini_id]
            pair_stats["total_count"] += 1
            if pair_success:
                pair_stats["success_count"] += 1
            
            pair_stats["success_rate"] = (
                pair_stats["success_count"] / pair_stats["total_count"]
                if pair_stats["total_count"] > 0
                else 0.5
            )
        
        return synergy_map
        
    except Exception as e:
        logger.error(f"Failed to analyze pair synergy: {e}")
        return {}


def save_router_diagnostic(
    selected_mini_id: str,
    candidates: List[tuple],
    operation: Optional[str],
    text_length: Optional[int],
    result: dict,
    router_decision_data: Dict[str, Any],
):
    """
    Router自己分析データを記録
    
    Parameters
    ----------
    selected_mini_id : str
        選択されたMini ID
    candidates : List[tuple]
        候補Miniのリスト (mini_id, mini_info, combined_score, context_score_with_synergy, pair_synergy_score)
    operation : Optional[str]
        タスク種別
    text_length : Optional[int]
        テキスト長
    result : dict
        実行結果
    router_decision_data : Dict[str, Any]
        Routerの判断データ（ELO、相性、疲労など）
    """
    try:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        
        success = result.get("status") == "ok"
        
        # 候補の情報を整理
        candidate_info = []
        for candidate in candidates:
            mini_id, mini_info, combined_score, context_score, synergy_score = candidate
            candidate_info.append({
                "mini_id": mini_id,
                "combined_score": combined_score,
                "context_score": context_score,
                "synergy_score": synergy_score,
                "elo_rating": get_elo_rating(mini_id),
                "load_score": mini_info.get("load_score", 999.0),
                "was_selected": mini_id == selected_mini_id,
            })
        
        entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "selected_mini_id": selected_mini_id,
            "operation": operation,
            "text_length": text_length,
            "success": success,
            "candidates": candidate_info,
            "router_decision": router_decision_data,
            "result": result,
        }
        
        with ROUTER_DIAGNOSTIC_FILE.open("a", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
            f.write("\n")
            
    except Exception as e:
        logger.warning(f"[hub_api] Failed to save router diagnostic: {e}")


def save_dispatch_log(mini_id: str, mini_info: dict, task: str, params: dict, result: dict, previous_mini_id: Optional[str] = None):
    """ディスパッチログを保存"""
    try:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        
        # レイテンシを計算（あれば）
        latency_ms = 0.0
        if "latency_ms" in result:
            latency_ms = result["latency_ms"]
        elif "latency" in result:
            latency_ms = result["latency"]
        
        entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "mini_id": mini_id,
            "health": mini_info.get("health", "unknown"),
            "load_score": mini_info.get("load_score", 0.0),
            "task": task,
            "params": params,
            "result": result
        }
        
        with DISPATCH_LOG_FILE.open("a", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
            f.write("\n")
        
        # 負荷情報を更新
        update_mini_load(mini_id, latency_ms)
        
        # ペア相性を更新
        success = result.get("status") == "ok"
        update_pair_synergy(previous_mini_id, mini_id, success)
        
        # ELOレートを更新
        if previous_mini_id:
            opponent_rating = get_elo_rating(previous_mini_id)
            update_elo_rating(mini_id, success, opponent_rating)
        else:
            # 対戦相手がいない場合は平均レートと対戦
            update_elo_rating(mini_id, success, None)
        
    except Exception as e:
        print(f"[hub_api] WARNING: Failed to save dispatch log: {e}")


@app.post("/api/minis/dispatch")
async def api_mini_dispatch(req: DispatchRequest):
    """最適なMiniを自動選択してタスクを転送（コンテキスト対応）"""
    global last_selected_mini_id  # global宣言を関数の最初に配置
    
    try:
        # コンテキスト情報を抽出
        operation = req.operation
        text_length = req.text_length
        
        # paramsからoperationやtext_lengthを取得（フォールバック）
        if not operation and req.params:
            operation = req.params.get("operation")
        if text_length is None and req.params:
            text_data = req.params.get("text", "")
            if isinstance(text_data, str):
                text_length = len(text_data)
        
        # 最適なMiniを選択（コンテキスト対応）
        # Router自己分析用に候補情報を取得するため、select_best_miniを拡張
        selected_result = select_best_mini(
            operation=operation,
            text_length=text_length,
            context=req.context,
        )
        
        if selected_result is None:
            return {
                "status": "error",
                "message": "No active Mini available"
            }
        
        mini_id, mini_info = selected_result
        
        # Router自己分析用データを準備（後で結果と一緒に記録）
        router_decision_data = {
            "operation": operation,
            "text_length": text_length,
            "selected_mini_elo": get_elo_rating(mini_id),
            "selected_mini_load_score": mini_info.get("load_score", 999.0),
            "selected_mini_synergy": get_pair_synergy_score(last_selected_mini_id, mini_id) if last_selected_mini_id else 0.5,
        }
        if GENERATION_MANAGER_AVAILABLE:
            try:
                generation_manager = get_generation_manager()
                meta = generation_manager.load_meta(mini_id)
                router_decision_data["selected_mini_fatigue"] = meta.fatigue
            except Exception:
                pass
        host = mini_info.get("host", "127.0.0.1")
        port = mini_info.get("port")
        
        if not port:
            return {
                "status": "error",
                "message": f"Selected Mini '{mini_id}' does not have a task port configured."
            }
        
        # Miniの/task/executeエンドポイントにPOST
        mini_task_url = f"http://{host}:{port}/task/execute"
        payload = {
            "task": req.task,
            "params": req.params
        }
        
        try:
            response = requests.post(mini_task_url, json=payload, timeout=10)
            response.raise_for_status()
            result = response.json()
            
            # ディスパッチログを保存（前回のMini IDを渡す）
            previous_mini_id = last_selected_mini_id if last_selected_mini_id != mini_id else None
            save_dispatch_log(mini_id, mini_info, req.task, req.params, result, previous_mini_id)
            
            # Router自己分析データを記録（候補情報は簡易的に取得）
            # 実際の候補情報はselect_best_mini内で保持する必要があるが、
            # 簡易実装として選択されたMiniの情報のみ記録
            try:
                # 候補情報を再取得（簡易実装）
                candidates_snapshot = []
                for candidate_id, candidate_info in mini_registry.items():
                    if candidate_info.get("health") in ["active", "slow"]:
                        candidates_snapshot.append((
                            candidate_id,
                            candidate_info,
                            0.0,  # combined_score (簡易実装では0.0)
                            0.5,  # context_score (簡易実装では0.5)
                            0.5,  # synergy_score (簡易実装では0.5)
                        ))
                
                save_router_diagnostic(
                    selected_mini_id=mini_id,
                    candidates=candidates_snapshot,
                    operation=operation,
                    text_length=text_length,
                    result=result,
                    router_decision_data=router_decision_data,
                )
            except Exception as e:
                logger.warning(f"Failed to save router diagnostic: {e}")
            
            # 成功した場合、フェロモンテーブルを更新
            if result.get("status") == "ok":
                latency_ms = mini_info.get("delay_sec", 0) * 1000
                success_rate = get_mini_success_rate(mini_id)
                recent_stability = get_mini_recent_stability(mini_id, mini_info)
                pheromone_weight = calculate_pheromone_weight(
                    success_rate, latency_ms, recent_stability
                )
                update_pheromone_table(mini_id, pheromone_weight)
            
            # 世代管理のDispatch回数をインクリメント
            if GENERATION_MANAGER_AVAILABLE:
                try:
                    generation_manager = get_generation_manager()
                    generation_manager.increment_dispatch_count()
                    
                    # 世代交代を実行すべきかチェック
                    if generation_manager.should_run_generation():
                        # Dispatchログを読み込む
                        dispatch_logs = []
                        try:
                            if DISPATCH_LOG_FILE.exists():
                                lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
                                dispatch_logs = [
                                    json.loads(l) for l in lines if l.strip()
                                ]
                        except Exception:
                            pass
                        
                        # 世代交代を実行
                        generation_result = generation_manager.run_generation(
                            mini_registry, dispatch_logs
                        )
                        logger.info(f"Generation cycle completed: {generation_result}")
                        
                        # Scout Miniのエリート昇格チェック
                        for mini_id, mini_info in mini_registry.items():
                            if "scout" in mini_id.lower() or mini_info.get("role") == "scout":
                                if generation_manager.check_scout_elite_promotion(
                                    mini_id, mini_info, dispatch_logs
                                ):
                                    logger.info(f"Scout {mini_id} is eligible for elite promotion!")
                except Exception as e:
                    logger.warning(f"Generation management error: {e}")
            
            return result
        except requests.exceptions.RequestException as e:
            error_result = {
                "status": "error",
                "message": f"Failed to communicate with Mini '{mini_id}': {e}"
            }
            # エラー時もログに記録
            save_dispatch_log(mini_id, mini_info, req.task, req.params, error_result)
            return error_result
            
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

# ============================================================
# 12. POST /api/minis/dispatch-multi —— 複数Miniに並列タスク転送
# ============================================================
def select_top_minis(count: int):
    """load_scoreが低い順に上位count個のMiniを選択"""
    # 健康状態を再計算
    for mini_id in mini_registry.keys():
        _calculate_mini_health_if_needed(mini_id)
    
    # 候補を絞り込む
    candidates = []
    for mini_id, mini_info in mini_registry.items():
        health = mini_info.get("health", "unknown")
        delay_sec = mini_info.get("delay_sec", 999.0)
        last_seen = mini_info.get("last_seen")
        
        # 条件チェック
        if health == "active" and delay_sec <= 10.0 and last_seen:
            load_score = mini_info.get("load_score", 999.0)
            candidates.append((mini_id, mini_info, load_score))
    
    if not candidates:
        return []
    
    # load_scoreでソート（昇順）
    candidates.sort(key=lambda x: x[2])
    
    # 上位count個を選択
    selected = candidates[:count]
    return [(mini_id, mini_info) for mini_id, mini_info, _ in selected]


async def execute_task_on_mini_async(client: httpx.AsyncClient, mini_id: str, mini_info: dict, task: str, params: dict):
    """1つのMiniに対してタスクを非同期実行"""
    host = mini_info.get("host", "127.0.0.1")
    port = mini_info.get("port")
    
    if not port:
        return mini_id, {
            "status": "error",
            "message": f"Mini '{mini_id}' does not have a task port configured."
        }
    
    mini_task_url = f"http://{host}:{port}/task/execute"
    payload = {
        "task": task,
        "params": params
    }
    
    try:
        response = await client.post(mini_task_url, json=payload, timeout=10.0)
        response.raise_for_status()
        result = response.json()
        return mini_id, result
    except Exception as e:
        return mini_id, {
            "status": "error",
            "message": f"Failed to communicate with Mini '{mini_id}': {e}"
        }


def save_dispatch_multi_log(task: str, params: dict, selected: list, results: dict):
    """複数ディスパッチログを保存"""
    try:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        
        entry = {
            "timestamp": datetime.datetime.now().isoformat(),
            "task": task,
            "params": params,
            "selected": selected,
            "results": results
        }
        
        with DISPATCH_MULTI_LOG_FILE.open("a", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
            f.write("\n")
    except Exception as e:
        print(f"[hub_api] WARNING: Failed to save dispatch multi log: {e}")


@app.post("/api/minis/dispatch-multi")
async def api_mini_dispatch_multi(req: MultiDispatchRequest):
    """複数のMiniを自動選択して並列でタスクを転送"""
    try:
        # 上位count個のMiniを選択
        selected_minis = select_top_minis(req.count)
        
        if not selected_minis:
            return {
                "status": "error",
                "message": "No active Mini available"
            }
        
        selected_ids = [mini_id for mini_id, _ in selected_minis]
        
        # 並列実行
        async with httpx.AsyncClient() as client:
            tasks = [
                execute_task_on_mini_async(client, mini_id, mini_info, req.task, req.params)
                for mini_id, mini_info in selected_minis
            ]
            results_list = await asyncio.gather(*tasks)
        
        # 結果を辞書形式に変換
        results = {}
        succeeded = []
        failed = []
        
        for mini_id, result in results_list:
            results[mini_id] = result
            if result.get("status") == "ok":
                succeeded.append(mini_id)
            else:
                failed.append(mini_id)
        
        # ログを保存
        save_dispatch_multi_log(req.task, req.params, selected_ids, results)
        
        # レスポンスを構築
        if failed:
            return {
                "status": "partial",
                "failed": failed,
                "succeeded": succeeded,
                "results": results
            }
        else:
            return {
                "status": "ok",
                "selected": selected_ids,
                "results": results
            }
            
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


# ============================================================
# クラスタ対応: スコア計算ヘルパー関数
# ============================================================
def compute_mini_score(
    success_count: int,
    error_count: int,
    avg_latency_ms: float,
    task_count: Optional[int] = None
) -> float:
    """
    Mini のスコアを計算する。
    
    クラスタプロファイル（cluster_profile）に応じて計算式が変わります：
    - "speed": スピード重視（高速Miniを優先）
    - "stable": 安定重視（成功率の高いMiniを優先）
    - "train": 新人育成（新規Miniにボーナス付与）
    
    Parameters
    ----------
    success_count : int
        成功回数
    error_count : int
        失敗回数
    avg_latency_ms : float
        平均レイテンシ（ミリ秒）
    task_count : int, optional
        タスク総数（指定されない場合は success_count + error_count を使用）
    
    Returns
    -------
    float
        スコア（-1.0 〜 1.0 の範囲）
        
    理論上の範囲:
    - 最良ケース（success_rate=1.0, error_rate=0.0, latency_penalty=0.0）: 1.0
    - 最悪ケース（success_rate=0.0, error_rate=1.0, latency_penalty=1.0）: -1.0
    - 実際の範囲は [-1.0, 1.0] に収まる
    """
    global cluster_profile
    
    if task_count is None:
        task_count = max(success_count + error_count, 1)
    
    success_rate = success_count / task_count
    error_rate = error_count / task_count
    
    # プロファイルに応じたスコア計算
    if cluster_profile == "speed":
        # STEP①: スピード重視型
        # 高速Miniを優先し、遅いMiniはスコアが大幅に下がる
        latency_penalty = min(avg_latency_ms / 500.0, 1.0)  # 500ms以上で最大ペナルティ
        score = success_rate - 0.5 * error_rate - 0.5 * latency_penalty
        
    elif cluster_profile == "stable":
        # STEP②: 安定重視型
        # 失敗を厳しく評価し、成功率の高いMiniのみが優先される
        latency_penalty = min(avg_latency_ms / 1200.0, 1.0)  # 1200ms以上で最大ペナルティ
        score = success_rate - 0.9 * error_rate - 0.1 * latency_penalty
        
    elif cluster_profile == "train":
        # STEP③: 新人育成型
        # 新規Mini（10タスク未満）にボーナスを付与して負荷分散
        latency_penalty = min(avg_latency_ms / 800.0, 1.0)
        newbie_bonus = 0.2 if task_count < 10 else 0.0
        score = success_rate - 0.7 * error_rate - 0.3 * latency_penalty + newbie_bonus
        
    else:
        # デフォルト: スピード重視
        latency_penalty = min(avg_latency_ms / 500.0, 1.0)
        score = success_rate - 0.5 * error_rate - 0.5 * latency_penalty
    
    # 念のため範囲を制限
    score = max(-1.0, min(1.0, score))
    
    return score


# ============================================================
# PUT /api/minis/elo/update —— ELOレーティング更新（RulesManagerMini用）
# ============================================================
class EloUpdateRequest(BaseModel):
    """ELOレーティング更新リクエストモデル"""
    mini_id: str
    elo: float


@app.put("/api/minis/elo/update")
async def api_update_elo(req: EloUpdateRequest):
    """
    MiniのELOレーティングを直接更新（RulesManagerMiniからの同期用）
    
    Parameters
    ----------
    req : EloUpdateRequest
        ELO更新リクエスト（mini_id, elo）
    
    Returns
    -------
    dict
        更新結果
    """
    try:
        logger.info(f"[hub_api] PUT /api/minis/elo/update called: mini_id={req.mini_id}, elo={req.elo}")
        logger.debug(f"[hub_api] elo_ratings before update: {dict(elo_ratings)}")
        
        # グローバル変数を更新（スレッドセーフな操作）
        elo_ratings[req.mini_id] = req.elo
        
        logger.info(f"[hub_api] ELO updated successfully: {req.mini_id} = {req.elo}")
        logger.debug(f"[hub_api] elo_ratings after update: {dict(elo_ratings)}")
        
        # 即座にレスポンスを返す
        response = {
            "status": "ok",
            "mini_id": req.mini_id,
            "elo": req.elo
        }
        logger.info(f"[hub_api] Returning ELO update response: {response}")
        return response
    except Exception as e:
        logger.error(f"[hub_api] ERROR in ELO update: {e}", exc_info=True)
        return {
            "status": "error",
            "message": str(e)
        }


# ============================================================
# GET /api/minis/elo —— ELOレーティング一覧取得（デバッグ用）
# ============================================================
@app.get("/api/minis/elo")
async def api_get_elo():
    """
    Hub APIが保持しているELOレーティングの一覧を取得（デバッグ用）
    
    Returns
    -------
    dict
        ELOレーティング一覧
    """
    return {
        "status": "ok",
        "elo_ratings": dict(elo_ratings),
        "count": len(elo_ratings)
    }


# ============================================================
# GET /api/minis/synergy —— 相性マップ一覧取得（デバッグ用）
# ============================================================
@app.get("/api/minis/synergy")
async def api_get_synergy():
    """
    Hub APIが保持している相性マップの一覧を取得（デバッグ用）
    
    Returns
    -------
    dict
        相性マップ一覧
    """
    # pair_synergy_mapの構造を簡略化して返す
    simplified_map = {}
    for mini_a, synergy_dict in pair_synergy_map.items():
        simplified_map[mini_a] = {}
        for mini_b, synergy_data in synergy_dict.items():
            if isinstance(synergy_data, dict):
                simplified_map[mini_a][mini_b] = synergy_data.get("success_rate", 0.5)
            else:
                simplified_map[mini_a][mini_b] = synergy_data
    
    return {
        "status": "ok",
        "synergy_map": simplified_map,
        "count": len(simplified_map)
    }


# ============================================================
# PUT /api/minis/synergy/update —— 相性スコア更新（RulesManagerMini用）
# ============================================================
class SynergyUpdateRequest(BaseModel):
    """相性スコア更新リクエストモデル"""
    mini_a: str
    mini_b: str
    synergy: float


@app.put("/api/minis/synergy/update")
async def api_update_synergy(req: SynergyUpdateRequest):
    """
    Mini間の相性スコアを直接更新（RulesManagerMiniからの同期用）
    
    Parameters
    ----------
    req : SynergyUpdateRequest
        相性更新リクエスト（mini_a, mini_b, synergy）
    
    Returns
    -------
    dict
        更新結果
    """
    try:
        logger.info(f"[hub_api] PUT /api/minis/synergy/update called: mini_a={req.mini_a}, mini_b={req.mini_b}, synergy={req.synergy}")
        
        # 双方向の相性を設定
        if req.mini_a not in pair_synergy_map:
            pair_synergy_map[req.mini_a] = {}
        if req.mini_b not in pair_synergy_map:
            pair_synergy_map[req.mini_b] = {}
        
        # 相性マップの構造: mini_a -> mini_b -> {"success_rate": float, "count": int}
        if req.mini_b not in pair_synergy_map[req.mini_a]:
            pair_synergy_map[req.mini_a][req.mini_b] = {"success_rate": 0.5, "count": 0}
        if req.mini_a not in pair_synergy_map[req.mini_b]:
            pair_synergy_map[req.mini_b][req.mini_a] = {"success_rate": 0.5, "count": 0}
        
        pair_synergy_map[req.mini_a][req.mini_b]["success_rate"] = req.synergy
        pair_synergy_map[req.mini_b][req.mini_a]["success_rate"] = req.synergy
        
        logger.info(f"[hub_api] Synergy updated successfully: {req.mini_a} <-> {req.mini_b} = {req.synergy}")
        
        # 即座にレスポンスを返す
        response = {
            "status": "ok",
            "mini_a": req.mini_a,
            "mini_b": req.mini_b,
            "synergy": req.synergy
        }
        logger.info(f"[hub_api] Returning Synergy update response: {response}")
        return response
    except Exception as e:
        logger.error(f"[hub_api] ERROR in Synergy update: {e}", exc_info=True)
        return {
            "status": "error",
            "message": str(e)
        }


# ============================================================
# クラスタ対応: POST /api/minis/report_metrics —— メトリクス報告
# ============================================================
class MiniMetricsReportRequest(BaseModel):
    """Mini メトリクス報告リクエストモデル"""
    mini_id: str
    success: bool
    latency_ms: float


@app.post("/api/minis/report_metrics")
async def api_report_metrics(req: MiniMetricsReportRequest):
    """
    Mini のタスク実行メトリクスを報告し、スコアを更新する
    
    Parameters
    ----------
    req : MiniMetricsReportRequest
        メトリクス報告リクエスト（mini_id, success, latency_ms）
    
    Returns
    -------
    dict
        更新後のメトリクス情報
    """
    try:
        # Registry に存在するか確認
        if req.mini_id not in mini_registry:
            return {
                "status": "error",
                "message": f"Mini '{req.mini_id}' not found in registry"
            }
        
        mini_info = mini_registry[req.mini_id]
        
        # メトリクスを更新
        mini_info["task_count"] = mini_info.get("task_count", 0) + 1
        mini_info["total_latency_ms"] = mini_info.get("total_latency_ms", 0.0) + req.latency_ms
        
        task_count = mini_info["task_count"]
        total_latency_ms = mini_info["total_latency_ms"]
        
        # 平均レイテンシを計算
        mini_info["avg_latency_ms"] = total_latency_ms / max(task_count, 1)
        
        # 成功/失敗カウントを更新
        if req.success:
            mini_info["success_count"] = mini_info.get("success_count", 0) + 1
        else:
            mini_info["error_count"] = mini_info.get("error_count", 0) + 1
        
        success_count = mini_info.get("success_count", 0)
        error_count = mini_info.get("error_count", 0)
        avg_latency_ms = mini_info["avg_latency_ms"]
        
        # スコアを計算（関数に切り出してチューニングしやすく）
        score = compute_mini_score(
            success_count=success_count,
            error_count=error_count,
            avg_latency_ms=avg_latency_ms
        )
        
        mini_info["score"] = score
        
        return {
            "status": "ok",
            "mini_id": req.mini_id,
            "score": score,
            "avg_latency_ms": mini_info["avg_latency_ms"],
            "task_count": task_count,
            "success_count": success_count,
            "error_count": error_count
        }
    
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


# ============================================================
# クラスタ対応: GET /cluster/metrics —— クラスタメトリクス集約
# ============================================================
def calculate_router_stats(window_seconds: int = 3600) -> Dict[str, Any]:
    """
    Router統計情報を計算
    
    Parameters
    ----------
    window_seconds : int
        集計対象の時間ウィンドウ（秒）
    
    Returns
    -------
    Dict[str, Any]
        Router統計情報
    """
    try:
        current_time = time.time()
        
        # Dispatchログを読み込む
        dispatch_logs = []
        if DISPATCH_LOG_FILE.exists():
            lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
            all_logs = [json.loads(l) for l in lines if l.strip()]
            
            # 時間ウィンドウでフィルタ
            for log in all_logs:
                log_time = datetime.datetime.fromisoformat(
                    log.get("timestamp", datetime.datetime.now().isoformat())
                ).timestamp()
                if current_time - log_time <= window_seconds:
                    dispatch_logs.append(log)
        
        # operation別のMini選択回数を集計
        operation_counts: Dict[str, Dict[str, int]] = {}
        total_selections = 0
        fallback_count = 0
        cooldown_count = 0
        
        # 負荷ペナルティの合計とカウント
        load_penalty_sum = 0.0
        load_penalty_count = 0
        
        for log in dispatch_logs:
            mini_id = log.get("mini_id")
            params = log.get("params", {})
            operation = params.get("operation") or log.get("task", "unknown")
            
            # operation別のカウント
            if operation not in operation_counts:
                operation_counts[operation] = {}
            if mini_id not in operation_counts[operation]:
                operation_counts[operation][mini_id] = 0
            operation_counts[operation][mini_id] += 1
            total_selections += 1
            
            # fallback判定（簡易版：resultにfallbackフラグがあれば）
            result = log.get("result", {})
            if result.get("fallback") or result.get("fallback_used"):
                fallback_count += 1
        
        # 負荷ペナルティを計算（各Miniの負荷から）
        if GENERATION_MANAGER_AVAILABLE:
            try:
                generation_manager = get_generation_manager()
                MAX_LOAD = 20
                
                for mini_id in mini_registry.keys():
                    meta = generation_manager.load_meta(mini_id)
                    load = meta.recent_dispatch_count
                    load_penalty = min(1.0, load / MAX_LOAD)
                    load_penalty_sum += load_penalty
                    load_penalty_count += 1
                    
                    # cooldown発生回数をカウント
                    if meta.cooldown_until_ts > current_time:
                        cooldown_count += 1
            except Exception:
                pass
        
        # 統計情報を構築
        stats = {
            "window_seconds": window_seconds,
            "total_selections": total_selections,
            "operation_counts": operation_counts,
            "operation_summary": {
                op: {
                    "total": sum(counts.values()),
                    "unique_minis": len(counts),
                    "top_minis": sorted(
                        counts.items(),
                        key=lambda x: x[1],
                        reverse=True
                    )[:5]  # 上位5件
                }
                for op, counts in operation_counts.items()
            },
            "load_penalty": {
                "average": load_penalty_sum / load_penalty_count if load_penalty_count > 0 else 0.0,
                "total_minis": load_penalty_count,
            },
            "fallback": {
                "count": fallback_count,
                "ratio": fallback_count / total_selections if total_selections > 0 else 0.0,
            },
            "cooldown": {
                "active_count": cooldown_count,
                "total_minis": len(mini_registry) if mini_registry else 0,
            },
            "timestamp": datetime.datetime.now().isoformat(),
        }
        
        return stats
        
    except Exception as e:
        logger.error(f"Failed to calculate router stats: {e}")
        return {
            "error": str(e),
            "timestamp": datetime.datetime.now().isoformat(),
        }


@app.get("/api/router/stats")
async def api_router_stats(window_seconds: int = 3600):
    """
    Router統計情報を取得
    
    Parameters
    ----------
    window_seconds : int
        集計対象の時間ウィンドウ（秒、デフォルト: 3600秒 = 1時間）
    
    Returns
    -------
    Dict[str, Any]
        Router統計情報
    """
    stats = calculate_router_stats(window_seconds=window_seconds)
    return stats


def get_evolution_timeline(window_seconds: int = 3600, event_types: Optional[List[str]] = None) -> List[Dict[str, Any]]:
    """
    進化タイムラインを取得
    
    Parameters
    ----------
    window_seconds : int
        集計対象の時間ウィンドウ（秒）
    event_types : Optional[List[str]]
        フィルタするイベント種別（Noneの場合は全て）
    
    Returns
    -------
    List[Dict[str, Any]]
        進化タイムラインイベントのリスト（時系列順）
    """
    try:
        if not EVOLUTION_TIMELINE_FILE.exists():
            return []
        
        current_time = time.time()
        timeline = []
        
        # タイムラインファイルを読み込む
        lines = EVOLUTION_TIMELINE_FILE.read_text(encoding="utf-8").strip().split("\n")
        for line in lines:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
                event_time = datetime.datetime.fromisoformat(event.get("timestamp", datetime.datetime.now().isoformat())).timestamp()
                
                # 時間ウィンドウでフィルタ
                if current_time - event_time > window_seconds:
                    continue
                
                # イベント種別でフィルタ
                if event_types and event.get("event_type") not in event_types:
                    continue
                
                timeline.append(event)
            except Exception:
                continue
        
        # 時系列でソート
        timeline.sort(key=lambda x: datetime.datetime.fromisoformat(
            x.get("timestamp", datetime.datetime.now().isoformat())
        ).timestamp())
        
        return timeline
        
    except Exception as e:
        logger.error(f"Failed to get evolution timeline: {e}")
        return []


@app.get("/api/evolution/timeline")
async def api_evolution_timeline(
    window_seconds: int = 3600,
    event_types: Optional[str] = None,
    mini_id: Optional[str] = None,
):
    """
    進化タイムラインを取得（Evolution Timeline Viewer）
    
    Parameters
    ----------
    window_seconds : int
        集計対象の時間ウィンドウ（秒、デフォルト: 3600秒 = 1時間）
    event_types : Optional[str]
        フィルタするイベント種別（カンマ区切り、例: "generation,mutation,elo"）
    mini_id : Optional[str]
        特定のMini IDでフィルタ
    
    Returns
    -------
    Dict[str, Any]
        進化タイムライン
    """
    # イベント種別をパース
    event_types_list = None
    if event_types:
        event_types_list = [t.strip() for t in event_types.split(",")]
    
    timeline = get_evolution_timeline(window_seconds=window_seconds, event_types=event_types_list)
    
    # Mini IDでフィルタ
    if mini_id:
        timeline = [e for e in timeline if e.get("mini_id") == mini_id]
    
    # イベント種別ごとの統計
    event_stats = {}
    for event in timeline:
        event_type = event.get("event_type", "unknown")
        event_stats[event_type] = event_stats.get(event_type, 0) + 1
    
    return {
        "timeline": timeline,
        "total_events": len(timeline),
        "event_stats": event_stats,
        "window_seconds": window_seconds,
        "timestamp": datetime.datetime.now().isoformat(),
    }


def calculate_swarm_heatmap(window_seconds: int = 3600) -> Dict[str, Any]:
    """
    スウォームヒートマップを計算（Mini × Operation × Load）
    
    Parameters
    ----------
    window_seconds : int
        集計対象の時間ウィンドウ（秒）
    
    Returns
    -------
    Dict[str, Any]
        スウォームヒートマップ
    """
    try:
        current_time = time.time()
        
        # Dispatchログを読み込む
        dispatch_logs = []
        if DISPATCH_LOG_FILE.exists():
            lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
            all_logs = [json.loads(l) for l in lines if l.strip()]
            
            # 時間ウィンドウでフィルタ
            for log in all_logs:
                log_time = datetime.datetime.fromisoformat(
                    log.get("timestamp", datetime.datetime.now().isoformat())
                ).timestamp()
                if current_time - log_time <= window_seconds:
                    dispatch_logs.append(log)
        
        # Mini × Operation マトリクス
        heatmap_matrix: Dict[str, Dict[str, Dict[str, Any]]] = {}
        
        # 全MiniとOperationのセットを収集
        all_minis = set()
        all_operations = set()
        
        for log in dispatch_logs:
            mini_id = log.get("mini_id")
            params = log.get("params", {})
            operation = params.get("operation") or log.get("task", "unknown")
            
            all_minis.add(mini_id)
            all_operations.add(operation)
            
            # マトリクスを初期化
            if mini_id not in heatmap_matrix:
                heatmap_matrix[mini_id] = {}
            if operation not in heatmap_matrix[mini_id]:
                heatmap_matrix[mini_id][operation] = {
                    "count": 0,
                    "success_count": 0,
                    "total_load": 0.0,
                    "avg_load": 0.0,
                }
            
            # 統計を更新
            stats = heatmap_matrix[mini_id][operation]
            stats["count"] += 1
            
            result = log.get("result", {})
            if result.get("status") == "ok":
                stats["success_count"] += 1
        
        # 負荷情報を追加
        if GENERATION_MANAGER_AVAILABLE:
            try:
                generation_manager = get_generation_manager()
                for mini_id in all_minis:
                    meta = generation_manager.load_meta(mini_id)
                    for operation in heatmap_matrix.get(mini_id, {}).keys():
                        if operation in heatmap_matrix[mini_id]:
                            stats = heatmap_matrix[mini_id][operation]
                            stats["total_load"] = meta.recent_dispatch_count
                            stats["avg_load"] = meta.dispatch_per_min
                            stats["fatigue"] = meta.fatigue
                            stats["elo_rating"] = get_elo_rating(mini_id)
            except Exception:
                pass
        
        # マトリクス形式に変換
        matrix = []
        for mini_id in sorted(all_minis):
            row = {"mini_id": mini_id}
            for operation in sorted(all_operations):
                if mini_id in heatmap_matrix and operation in heatmap_matrix[mini_id]:
                    stats = heatmap_matrix[mini_id][operation]
                    row[operation] = {
                        "count": stats["count"],
                        "success_rate": stats["success_count"] / stats["count"] if stats["count"] > 0 else 0.0,
                        "load": stats.get("avg_load", 0.0),
                        "fatigue": stats.get("fatigue", 0.0),
                        "elo_rating": stats.get("elo_rating", elo_default_rating),
                    }
                else:
                    row[operation] = {
                        "count": 0,
                        "success_rate": 0.0,
                        "load": 0.0,
                        "fatigue": 0.0,
                        "elo_rating": elo_default_rating,
                    }
            matrix.append(row)
        
        return {
            "matrix": matrix,
            "minis": sorted(all_minis),
            "operations": sorted(all_operations),
            "window_seconds": window_seconds,
            "timestamp": datetime.datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"Failed to calculate swarm heatmap: {e}")
        return {
            "error": str(e),
            "timestamp": datetime.datetime.now().isoformat(),
        }


@app.get("/api/swarm/heatmap")
async def api_swarm_heatmap(window_seconds: int = 3600):
    """
    スウォームヒートマップを取得（Mini × Operation × Load）
    
    Parameters
    ----------
    window_seconds : int
        集計対象の時間ウィンドウ（秒、デフォルト: 3600秒 = 1時間）
    
    Returns
    -------
    Dict[str, Any]
        スウォームヒートマップ
    """
    heatmap = calculate_swarm_heatmap(window_seconds=window_seconds)
    return heatmap


def analyze_router_diagnostic(window_seconds: int = 3600) -> Dict[str, Any]:
    """
    Router自己分析データを分析
    
    Parameters
    ----------
    window_seconds : int
        集計対象の時間ウィンドウ（秒）
    
    Returns
    -------
    Dict[str, Any]
        Router自己分析結果
    """
    try:
        if not ROUTER_DIAGNOSTIC_FILE.exists():
            return {
                "total_decisions": 0,
                "success_rate": 0.0,
                "error_rate": 0.0,
                "fallback_rate": 0.0,
                "decision_accuracy": {},
                "operation_stats": {},
                "mini_selection_stats": {},
            }
        
        current_time = time.time()
        diagnostic_logs = []
        
        # ログを読み込む
        lines = ROUTER_DIAGNOSTIC_FILE.read_text(encoding="utf-8").strip().split("\n")
        for line in lines:
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
                entry_time = datetime.datetime.fromisoformat(
                    entry.get("timestamp", datetime.datetime.now().isoformat())
                ).timestamp()
                
                if current_time - entry_time <= window_seconds:
                    diagnostic_logs.append(entry)
            except Exception:
                continue
        
        if not diagnostic_logs:
            return {
                "total_decisions": 0,
                "success_rate": 0.0,
                "error_rate": 0.0,
                "fallback_rate": 0.0,
                "decision_accuracy": {},
                "operation_stats": {},
                "mini_selection_stats": {},
            }
        
        # 統計を計算
        total_decisions = len(diagnostic_logs)
        success_count = sum(1 for log in diagnostic_logs if log.get("success", False))
        error_count = sum(1 for log in diagnostic_logs if not log.get("success", False))
        
        success_rate = success_count / total_decisions if total_decisions > 0 else 0.0
        error_rate = error_count / total_decisions if total_decisions > 0 else 0.0
        
        # Operation別統計
        operation_stats = defaultdict(lambda: {"total": 0, "success": 0, "error": 0})
        for log in diagnostic_logs:
            operation = log.get("operation", "unknown")
            operation_stats[operation]["total"] += 1
            if log.get("success", False):
                operation_stats[operation]["success"] += 1
            else:
                operation_stats[operation]["error"] += 1
        
        # Mini選択統計
        mini_selection_stats = defaultdict(lambda: {"selected": 0, "success": 0, "error": 0})
        for log in diagnostic_logs:
            selected_mini_id = log.get("selected_mini_id", "unknown")
            mini_selection_stats[selected_mini_id]["selected"] += 1
            if log.get("success", False):
                mini_selection_stats[selected_mini_id]["success"] += 1
            else:
                mini_selection_stats[selected_mini_id]["error"] += 1
        
        # 判断精度を計算（選択されたMiniが最適だったか）
        decision_accuracy = {
            "correct_selections": 0,
            "incorrect_selections": 0,
            "total_with_candidates": 0,
        }
        
        for log in diagnostic_logs:
            candidates = log.get("candidates", [])
            if len(candidates) > 1:
                decision_accuracy["total_with_candidates"] += 1
                selected_mini_id = log.get("selected_mini_id", "")
                
                # 候補をスコアでソート
                sorted_candidates = sorted(
                    candidates,
                    key=lambda x: x.get("combined_score", 0.0),
                    reverse=True
                )
                
                # 最適な候補を取得
                best_candidate = sorted_candidates[0] if sorted_candidates else None
                
                if best_candidate and best_candidate.get("mini_id") == selected_mini_id:
                    decision_accuracy["correct_selections"] += 1
                else:
                    decision_accuracy["incorrect_selections"] += 1
        
        accuracy_rate = (
            decision_accuracy["correct_selections"] / decision_accuracy["total_with_candidates"]
            if decision_accuracy["total_with_candidates"] > 0
            else 0.0
        )
        
        return {
            "total_decisions": total_decisions,
            "success_rate": success_rate,
            "error_rate": error_rate,
            "fallback_rate": 0.0,  # フォールバック発生率（将来実装）
            "decision_accuracy": {
                **decision_accuracy,
                "accuracy_rate": accuracy_rate,
            },
            "operation_stats": dict(operation_stats),
            "mini_selection_stats": dict(mini_selection_stats),
            "window_seconds": window_seconds,
            "timestamp": datetime.datetime.now().isoformat(),
        }
        
    except Exception as e:
        logger.error(f"Failed to analyze router diagnostic: {e}")
        return {
            "error": str(e),
            "timestamp": datetime.datetime.now().isoformat(),
        }


@app.get("/api/router/diagnostic")
async def api_router_diagnostic(window_seconds: int = 3600):
    """
    Router自己分析データを取得
    
    Parameters
    ----------
    window_seconds : int
        集計対象の時間ウィンドウ（秒、デフォルト: 3600秒 = 1時間）
    
    Returns
    -------
    Dict[str, Any]
        Router自己分析結果
    """
    return analyze_router_diagnostic(window_seconds=window_seconds)


@app.get("/api/router/synergy")
async def api_router_synergy(window_seconds: int = 3600):
    """
    ペア相性マップを取得（Mini同士のシナジー分析）
    
    Parameters
    ----------
    window_seconds : int
        分析対象の時間ウィンドウ（秒、デフォルト: 3600秒 = 1時間）
    
    Returns
    -------
    Dict[str, Any]
        ペア相性マップ
    """
    # ログから最新の相性を分析
    synergy_map = analyze_pair_synergy_from_logs(window_seconds=window_seconds)
    
    # メモリ上の相性マップとマージ
    merged_map = {}
    for mini_a, pairs in pair_synergy_map.items():
        if mini_a not in merged_map:
            merged_map[mini_a] = {}
        for mini_b, stats in pairs.items():
            merged_map[mini_a][mini_b] = stats
    
    # ログから分析した相性をマージ
    for mini_a, pairs in synergy_map.items():
        if mini_a not in merged_map:
            merged_map[mini_a] = {}
        for mini_b, stats in pairs.items():
            if mini_b not in merged_map[mini_a]:
                merged_map[mini_a][mini_b] = stats
            else:
                # 既存の統計とマージ（重み付き平均）
                existing = merged_map[mini_a][mini_b]
                total_count = existing["total_count"] + stats["total_count"]
                if total_count > 0:
                    merged_map[mini_a][mini_b] = {
                        "success_count": existing["success_count"] + stats["success_count"],
                        "total_count": total_count,
                        "success_rate": (existing["success_count"] + stats["success_count"]) / total_count,
                    }
    
    # トップペアを抽出
    top_pairs = []
    for mini_a, pairs in merged_map.items():
        for mini_b, stats in pairs.items():
            if stats["total_count"] >= 3:  # 最低3回のペア実行が必要
                top_pairs.append({
                    "mini_a": mini_a,
                    "mini_b": mini_b,
                    "success_rate": stats["success_rate"],
                    "total_count": stats["total_count"],
                })
    
    # 成功率でソート
    top_pairs.sort(key=lambda x: x["success_rate"], reverse=True)
    
    return {
        "synergy_map": merged_map,
        "top_pairs": top_pairs[:20],  # 上位20ペア
        "window_seconds": window_seconds,
        "timestamp": datetime.datetime.now().isoformat(),
    }


@app.get("/cluster/metrics")
async def cluster_metrics():
    """
    クラスタ全体のメトリクスを集約して返す（簡易 Meta Controller）
    
    Returns
    -------
    dict
        クラスタメトリクス
        - status: "ok" | "error"
        - summary: サマリー情報
        - stats: 統計情報
    """
    try:
        # 各Miniの健康状態を再計算
        for mini_id in mini_registry.keys():
            _calculate_mini_health_if_needed(mini_id)
        
        # role別のカウント
        by_role = {}
        all_scores = []
        best_mini = None
        worst_mini = None
        best_score = float("-inf")
        worst_score = float("inf")
        
        for mini_id, mini_info in mini_registry.items():
            role = mini_info.get("role", "general_mini")
            by_role[role] = by_role.get(role, 0) + 1
            
            score = mini_info.get("score", 0.0)
            if score != 0.0:  # スコアが設定されている場合のみ
                all_scores.append(score)
                
                if score > best_score:
                    best_score = score
                    best_mini = {
                        "mini_id": mini_id,
                        "score": score,
                        "role": role,
                        "avg_latency_ms": mini_info.get("avg_latency_ms", 0.0),
                        "task_count": mini_info.get("task_count", 0)
                    }
                
                if score < worst_score:
                    worst_score = score
                    worst_mini = {
                        "mini_id": mini_id,
                        "score": score,
                        "role": role,
                        "avg_latency_ms": mini_info.get("avg_latency_ms", 0.0),
                        "task_count": mini_info.get("task_count", 0)
                    }
        
        # 平均スコアを計算
        avg_score = sum(all_scores) / len(all_scores) if all_scores else 0.0
        
        return {
            "status": "ok",
            "summary": {
                "total_minis": len(mini_registry),
                "by_role": by_role
            },
            "stats": {
                "avg_score": round(avg_score, 3),
                "best_mini": best_mini,
                "worst_mini": worst_mini if worst_mini else None
            }
        }
    
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


# ============================================================
# クラスタ対応: クラスタプロファイル管理 API
# ============================================================
@app.get("/cluster/profile")
async def get_cluster_profile():
    """
    現在のクラスタプロファイルを取得
    
    Returns
    -------
    dict
        プロファイル情報
        - status: "ok"
        - profile: "speed" | "stable" | "train"
        - description: プロファイルの説明
    """
    global cluster_profile
    
    profile_descriptions = {
        "speed": "スピード重視: 高速Miniを優先し、遅いMiniはスコアが大幅に下がる",
        "stable": "安定重視: 失敗を厳しく評価し、成功率の高いMiniのみが優先される",
        "train": "新人育成: 新規Mini（10タスク未満）にボーナスを付与して負荷分散"
    }
    
    return {
        "status": "ok",
        "profile": cluster_profile,
        "description": profile_descriptions.get(cluster_profile, "不明なプロファイル")
    }


@app.post("/cluster/set_profile")
async def set_cluster_profile(mode: str = "speed"):
    """
    クラスタプロファイルを設定
    
    Parameters
    ----------
    mode : str
        プロファイルモード
        - "speed": スピード重視
        - "stable": 安定重視
        - "train": 新人育成
    
    Returns
    -------
    dict
        設定結果
    """
    global cluster_profile
    
    valid_modes = ["speed", "stable", "train"]
    
    if mode not in valid_modes:
        return {
            "status": "error",
            "message": f"Invalid profile mode: {mode}. Valid modes: {valid_modes}",
            "current_profile": cluster_profile
        }
    
    old_profile = cluster_profile
    cluster_profile = mode
    
    profile_descriptions = {
        "speed": "スピード重視: 高速Miniを優先し、遅いMiniはスコアが大幅に下がる",
        "stable": "安定重視: 失敗を厳しく評価し、成功率の高いMiniのみが優先される",
        "train": "新人育成: 新規Mini（10タスク未満）にボーナスを付与して負荷分散"
    }
    
    return {
        "status": "ok",
        "previous_profile": old_profile,
        "current_profile": cluster_profile,
        "description": profile_descriptions[mode],
        "message": f"Cluster profile changed from '{old_profile}' to '{mode}'"
    }


# ============================================================
# Hub起動時: Mini自動起動（オプション）
# ============================================================
def load_elo_ratings():
    """ELOレーティングをJSONファイルから読み込む"""
    print(f"[HubBoot] load_elo_ratings() called, ELO_FILE: {ELO_FILE}")
    if ELO_FILE.exists():
        try:
            with ELO_FILE.open("r", encoding="utf-8") as f:
                loaded_ratings = json.load(f)
                elo_ratings.update(loaded_ratings)
                print(f"[HubBoot] ELO ratings loaded from {ELO_FILE}: {len(loaded_ratings)} entries")
                logger.info(f"[HubBoot] ELO ratings loaded from {ELO_FILE}: {len(loaded_ratings)} entries")
        except Exception as e:
            print(f"[HubBoot] ERROR: Failed to load ELO ratings from {ELO_FILE}: {e}")
            logger.warning(f"[HubBoot] Failed to load ELO ratings from {ELO_FILE}: {e}")
    else:
        print(f"[HubBoot] WARNING: ELO file not found at {ELO_FILE}, using empty ratings")
        logger.info(f"[HubBoot] ELO file not found at {ELO_FILE}, using empty ratings")


def load_synergy_map():
    """相性マップをJSONファイルから読み込む"""
    print(f"[HubBoot] load_synergy_map() called, SYNERGY_FILE: {SYNERGY_FILE}")
    if SYNERGY_FILE.exists():
        try:
            with SYNERGY_FILE.open("r", encoding="utf-8") as f:
                loaded_synergy = json.load(f)
                # RulesManagerMiniの形式（mini_id -> {other_mini_id: synergy_value}）を
                # Hub APIの形式（mini_a -> mini_b -> {"success_rate": value, "count": 0}）に変換
                for mini_a, synergy_dict in loaded_synergy.items():
                    if mini_a not in pair_synergy_map:
                        pair_synergy_map[mini_a] = {}
                    for mini_b, synergy_value in synergy_dict.items():
                        if mini_b not in pair_synergy_map[mini_a]:
                            pair_synergy_map[mini_a][mini_b] = {"success_rate": 0.5, "count": 0}
                        pair_synergy_map[mini_a][mini_b]["success_rate"] = synergy_value
                        # 双方向の相性を設定
                        if mini_b not in pair_synergy_map:
                            pair_synergy_map[mini_b] = {}
                        if mini_a not in pair_synergy_map[mini_b]:
                            pair_synergy_map[mini_b][mini_a] = {"success_rate": 0.5, "count": 0}
                        pair_synergy_map[mini_b][mini_a]["success_rate"] = synergy_value
                print(f"[HubBoot] Synergy map loaded from {SYNERGY_FILE}: {len(loaded_synergy)} entries")
                logger.info(f"[HubBoot] Synergy map loaded from {SYNERGY_FILE}: {len(loaded_synergy)} entries")
        except Exception as e:
            print(f"[HubBoot] ERROR: Failed to load synergy map from {SYNERGY_FILE}: {e}")
            logger.warning(f"[HubBoot] Failed to load synergy map from {SYNERGY_FILE}: {e}")
    else:
        print(f"[HubBoot] WARNING: Synergy file not found at {SYNERGY_FILE}, using empty map")
        logger.info(f"[HubBoot] Synergy file not found at {SYNERGY_FILE}, using empty map")


@app.on_event("startup")
async def hub_startup():
    """
    Hub起動時に、ELO/Synergyを読み込み、環境変数NOSTALL_AUTO_MINISが有効な場合、Miniを自動起動する
    """
    try:
        print("[HubBoot] Hub API startup event triggered")
        print(f"[HubBoot] ELO_FILE path: {ELO_FILE}")
        print(f"[HubBoot] SYNERGY_FILE path: {SYNERGY_FILE}")
        print(f"[HubBoot] ELO_FILE exists: {ELO_FILE.exists()}")
        print(f"[HubBoot] SYNERGY_FILE exists: {SYNERGY_FILE.exists()}")
        
        # ELO/SynergyをJSONファイルから読み込む（エラーが発生しても続行）
        try:
            load_elo_ratings()
        except Exception as e:
            print(f"[HubBoot] ERROR: Failed to load ELO ratings (non-fatal): {e}")
            logger.error(f"[HubBoot] Failed to load ELO ratings: {e}", exc_info=True)
        
        try:
            load_synergy_map()
        except Exception as e:
            print(f"[HubBoot] ERROR: Failed to load synergy map (non-fatal): {e}")
            logger.error(f"[HubBoot] Failed to load synergy map: {e}", exc_info=True)
        
        print("[HubBoot] ✅ Hub API startup completed successfully")
        
        auto_minis = os.getenv("NOSTALL_AUTO_MINIS", "").lower()
        
        if auto_minis not in ["1", "true", "yes"]:
            return
        
        print("[HubBoot] Auto-starting Minis via mini_manager.py")
        
        try:
            # hub_api.pyの場所からプロジェクトルートを取得
            hub_dir = Path(__file__).resolve().parent
            project_root = hub_dir.parent.parent  # no_stall_ai/no_stall -> no_stall_ai -> compression_project
            mini_manager_path = project_root / "mini_manager.py"
            
            if not mini_manager_path.exists():
                print(f"[HubBoot] WARNING: mini_manager.py not found at {mini_manager_path}")
                return
            
            # mini_manager.py start-allを実行
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NEW_CONSOLE
            
            subprocess.Popen(
                ["python", str(mini_manager_path), "start-all"],
                cwd=str(project_root),
                creationflags=creation_flags
            )
            
            print("[HubBoot] Mini auto-start command sent")
            
        except Exception as e:
            print(f"[HubBoot] WARNING: Failed to auto-start Minis: {e}")
            logger.warning(f"[HubBoot] Failed to auto-start Minis: {e}", exc_info=True)
    
    except Exception as e:
        # startupイベントで予期しない例外が発生しても、アプリケーションは起動を続行
        print(f"[HubBoot] FATAL ERROR in startup event: {e}")
        logger.error(f"[HubBoot] FATAL ERROR in startup event: {e}", exc_info=True)
        print("[HubBoot] ⚠️  Hub API will continue running despite startup errors")


# ============================================================
# POST /cluster/start_minis - Mini起動エンドポイント（オプション）
# ============================================================
@app.get("/hub/shadow/status")
async def hub_shadow_status():
    """Shadow Commanderの状態を監視"""
    try:
        import requests
        shadow_health = requests.get("http://127.0.0.1:8202/health", timeout=2)
        if shadow_health.status_code == 200:
            shadow_data = shadow_health.json()
            # Commanderの直接ヘルスチェック
            try:
                commander_health = requests.get("http://127.0.0.1:8200/health", timeout=1)
                commander_direct_up = commander_health.status_code == 200
            except Exception:
                commander_direct_up = False
            
            return {
                "status": "ok",
                "shadow_mode": shadow_data.get("mode", "unknown"),
                "commander_up": shadow_data.get("commander_up", False),
                "hub_up": shadow_data.get("hub_up", False),
                "queued": shadow_data.get("queued", 0),
                "commander_direct_up": commander_direct_up,
            }
        else:
            return {
                "status": "error",
                "message": "Shadow Commander not responding"
            }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


@app.post("/cluster/start_minis")
async def start_minis():
    """
    Miniを起動する管理エンドポイント
    
    Returns
    -------
    dict
        実行結果
    """
    try:
        # hub_api.pyの場所からプロジェクトルートを取得
        hub_dir = Path(__file__).resolve().parent
        project_root = hub_dir.parent.parent
        mini_manager_path = project_root / "mini_manager.py"
        
        if not mini_manager_path.exists():
            return {
                "status": "error",
                "message": f"mini_manager.py not found at {mini_manager_path}"
            }
        
        # mini_manager.py start-allを実行
        creation_flags = 0
        if sys.platform == "win32":
            creation_flags = subprocess.CREATE_NEW_CONSOLE
        
        subprocess.Popen(
            ["python", str(mini_manager_path), "start-all"],
            cwd=str(project_root),
            creationflags=creation_flags
        )
        
        return {
            "status": "ok",
            "message": "Mini start command sent"
        }
        
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


# ============================================================
# GET /api/generation/status - 世代管理ステータス取得
# ============================================================
@app.get("/api/generation/status")
async def get_generation_status():
    """
    世代管理のステータスを取得
    
    Returns
    -------
    dict
        世代管理ステータス
    """
    if not GENERATION_MANAGER_AVAILABLE:
        return {
            "status": "error",
            "message": "Generation manager not available"
        }
    
    try:
        generation_manager = get_generation_manager()
        
        # すべてのMiniのメタ情報を取得
        meta_list = []
        for mini_id in mini_registry.keys():
            meta = generation_manager.load_meta(mini_id)
            meta_list.append(meta.to_dict())
        
        # 適応度でソート
        meta_list.sort(key=lambda x: x["fitness"], reverse=True)
        
        return {
            "status": "ok",
            "total_minis": len(meta_list),
            "next_generation_time": generation_manager.last_generation_time + generation_manager.generation_interval_seconds,
            "dispatch_count": generation_manager.dispatch_count,
            "dispatch_threshold": generation_manager.generation_interval_dispatches,
            "minis": meta_list,
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


# ============================================================
# POST /api/generation/run - 手動で世代交代を実行
# ============================================================
@app.post("/api/generation/run")
async def run_generation_manually():
    """
    手動で世代交代を実行
    
    Returns
    -------
    dict
        世代交代結果
    """
    if not GENERATION_MANAGER_AVAILABLE:
        return {
            "status": "error",
            "message": "Generation manager not available"
        }
    
    try:
        generation_manager = get_generation_manager()
        
        # Dispatchログを読み込む
        dispatch_logs = []
        try:
            if DISPATCH_LOG_FILE.exists():
                lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
                dispatch_logs = [
                    json.loads(l) for l in lines if l.strip()
                ]
        except Exception:
            pass
        
        # 世代交代を実行
        generation_result = generation_manager.run_generation(
            mini_registry, dispatch_logs
        )
        
        return {
            "status": "ok",
            "result": generation_result
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


# ============================================================
# GET /api/router/stats - Router統計情報（operation別Mini採用ヒートマップ）
# ============================================================
@app.get("/api/router/stats")
async def get_router_stats():
    """
    Router統計情報を取得（operation別Mini採用ヒートマップ）
    
    Returns
    -------
    dict
        Router統計情報
    """
    try:
        # Dispatchログを読み込む
        dispatch_logs = []
        try:
            if DISPATCH_LOG_FILE.exists():
                lines = DISPATCH_LOG_FILE.read_text(encoding="utf-8").strip().split("\n")
                dispatch_logs = [
                    json.loads(l) for l in lines if l.strip()
                ]
        except Exception:
            pass
        
        # operation別の統計を集計
        operation_stats = defaultdict(lambda: defaultdict(int))
        operation_success = defaultdict(lambda: defaultdict(int))
        
        for log in dispatch_logs:
            mini_id = log.get("mini_id", "unknown")
            task = log.get("task", "unknown")
            operation = log.get("params", {}).get("operation") or task
            success = log.get("result", {}).get("status") == "ok"
            
            operation_stats[operation][mini_id] += 1
            if success:
                operation_success[operation][mini_id] += 1
        
        # ヒートマップデータを構築
        heatmap_data = {}
        for operation, mini_counts in operation_stats.items():
            operation_data = {}
            total_count = sum(mini_counts.values())
            
            for mini_id, count in mini_counts.items():
                success_count = operation_success[operation].get(mini_id, 0)
                success_rate = success_count / count if count > 0 else 0.0
                usage_rate = count / total_count if total_count > 0 else 0.0
                
                operation_data[mini_id] = {
                    "count": count,
                    "success_count": success_count,
                    "success_rate": success_rate,
                    "usage_rate": usage_rate,
                }
            
            heatmap_data[operation] = operation_data
        
        # 全体統計
        total_dispatches = len(dispatch_logs)
        unique_operations = len(operation_stats)
        unique_minis = len(set(log.get("mini_id") for log in dispatch_logs))
        
        return {
            "status": "ok",
            "total_dispatches": total_dispatches,
            "unique_operations": unique_operations,
            "unique_minis": unique_minis,
            "heatmap": heatmap_data,
            "timestamp": datetime.datetime.now().isoformat(),
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

