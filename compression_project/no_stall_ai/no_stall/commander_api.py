"""
Commander API
Mini Clarify / Commit manager
"""
import sys
from pathlib import Path

# PYTHONPATH設定: プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, APIRouter
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import json
import importlib.util
import httpx
import logging

# ロガー設定
logger = logging.getLogger("commander_api")

# Structure checker import
from .structure_checker import run_structure_check, StructureCheckError

# Relay Manager import
from .relay_manager import RelayManager

# Connectivity Checker import
from no_stall_ai.no_stall.mini_connectivity import ConnectivityChecker

# Recovery Helper import
from no_stall_ai.no_stall.mini_recovery import RecoveryHelper

# commander.py を importlib 方式でインポート（commander/ フォルダとの名前衝突を回避）
commander_file_path = Path(__file__).parent / "commander.py"
spec = importlib.util.spec_from_file_location("no_stall_ai.no_stall.commander", commander_file_path)
commander = importlib.util.module_from_spec(spec)
spec.loader.exec_module(commander)

# 関数名の変更に対応: run_clarify_commit_flow → run_clarify_commit_pipeline
run_clarify_commit_flow = getattr(commander, 'run_clarify_commit_pipeline', None)
if run_clarify_commit_flow is None:
    # 旧名でフォールバック
    run_clarify_commit_flow = getattr(commander, 'run_clarify_commit_flow', None)

run_parallel_commit_flow = getattr(commander, 'run_parallel_commit_flow', None)

# ルーターを作成（commander.pyにincludeするため）
router = APIRouter(prefix="/commander", tags=["commander"])

# Factory API専用ルーターをインポート
from .factory.factory_router import factory_router, set_factory_hub, set_factory_scheduler, set_exploration_mode_manager, set_exploration_mode_manager

# 後方互換性のため、appも作成（独立実行時用）
app = FastAPI(title="NoStall Commander API", version="1.0.0")
# ルーターをappにinclude（独立実行時にも動作するように）
app.include_router(router)
# ★これが Factory 用ルーターの最終形（prefix をここで指定）
app.include_router(factory_router, prefix="/api/factory")

# ====== ログ設定 ======
# 詳細ログモード（True: 詳細出力, False: 軽量出力）
VERBOSE_LOG = True  # 環境変数 VERBOSE_LOG で上書き可能

import os
if "VERBOSE_LOG" in os.environ:
    VERBOSE_LOG = os.environ["VERBOSE_LOG"].lower() in ("true", "1", "yes")

# RelayManager インスタンスの生成
relay_manager = RelayManager()

# ConnectivityChecker インスタンスの生成
connectivity_checker = ConnectivityChecker()

# RecoveryHelper インスタンスの生成
recovery_helper = RecoveryHelper()


# Startup event: Structure check
@app.on_event("startup")
async def startup_verify():
    try:
        run_structure_check(verbose=True)
    except StructureCheckError as e:
        print("\n==============================")
        print("[FATAL] Structure check failed")
        print(e)
        print("==============================\n")
        raise e  # 起動中止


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


# -------------------------
# Health check
# -------------------------
@router.get("/health")
async def commander_health():
    """
    Commander API のヘルスチェック
    
    connectivity_check 結果を含む。
    Hub が落ちている場合でも、安定した JSON レスポンスを返す。
    """
    try:
        connectivity_result = connectivity_checker.check_overall_connectivity()
        connectivity_dict = connectivity_result.to_dict()
        
        # Hub が落ちている場合のエラータイプを確認
        if connectivity_result.status == "error":
            # Hub に接続できない場合
            if connectivity_result.error_type == "hub_unreachable" or "Hub API" in (connectivity_result.error_summary or ""):
                return {
                    "status": "error",
                    "commander": "running",
                    "error_type": "hub_unreachable",
                    "message": "Hub API is not reachable",
                    "connectivity": connectivity_dict,
                    "timestamp": datetime.now().isoformat()
                }
        
        return {
            "status": "ok",
            "commander": "running",
            "connectivity": connectivity_dict,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        # 例外が発生した場合も安定した形式で返す
        return {
            "status": "error",
            "commander": "running",
            "error_type": "exception",
            "message": str(e),
            "connectivity": {
                "status": "error",
                "error": str(e),
                "error_type": "exception",
                "timestamp": datetime.now().isoformat()
            },
            "timestamp": datetime.now().isoformat()
        }


@router.get("/connectivity")
async def commander_connectivity():
    """
    Connectivity Check 専用エンドポイント
    
    稼働Miniの一覧取得、疎通チェック、全体導通チェックを実行する。
    Hub が落ちている場合でも、安定した JSON レスポンスを返す。
    """
    try:
        connectivity_result = connectivity_checker.check_overall_connectivity()
        result_dict = connectivity_result.to_dict()
        
        # Hub が落ちている場合のエラータイプを確認
        if connectivity_result.status == "error":
            # Hub に接続できない場合
            if connectivity_result.error_type == "hub_unreachable" or "Hub API" in (connectivity_result.error_summary or ""):
                result_dict["error_type"] = "hub_unreachable"
                result_dict["message"] = "Hub API is not reachable"
        
        return result_dict
    except Exception as e:
        # 例外が発生した場合も安定した形式で返す
        return {
            "status": "error",
            "error_type": "exception",
            "message": str(e),
            "timestamp": datetime.now().isoformat(),
            "total_minis": 0,
            "available_minis": 0,
            "failed_minis": 0,
            "mini_details": [],
            "overall_path_check": {},
            "error_summary": str(e)
        }


# -------------------------
# Request Models
# -------------------------
class RunRequest(BaseModel):
    text: str
    operation: Optional[str] = "summarize"
    max_retries: Optional[int] = 3


class ParallelRequest(BaseModel):
    text: str
    operation: Optional[str] = "summarize"
    max_candidates: Optional[int] = 2
    max_retries: Optional[int] = 3


class RelayRequest(BaseModel):
    text: str
    operation: Optional[str] = "summarize"
    max_retries: Optional[int] = 3


class ExecutionRequest(BaseModel):
    """ExecutionMiniリクエスト"""
    language: str  # "python" または "powershell"
    code: str
    timeout: Optional[float] = None
    max_attempts: Optional[int] = None


# -------------------------
# Routes
# -------------------------
@router.post("/run")
async def commander_run(req: RunRequest):
    """
    Commander API: Clarify → Commit フローを実行
    
    ClarifyMini がエラーを返した場合、RecoveryHelper を使用して
    リカバリ提案を含むレスポンスを返す。
    
    負荷制御（Throttle）が有効な場合、リクエスト数が上限を超えると
    エラーを返す。
    """
    # 負荷制御チェック
    from no_stall_ai.no_stall.commander import check_throttle
    throttle_allowed, throttle_error = check_throttle()
    if not throttle_allowed:
        return {
            "status": "error",
            "message": "throttled",
            "error_type": "throttle",
            "detail": f"Request rate limit exceeded. Please try again later."
        }
    
    result = run_clarify_commit_flow(
        text=req.text,
        operation=req.operation,
        max_retries=req.max_retries,
    )
    
    # エラーが発生した場合、RecoveryHelper を使用して提案を追加
    if result.get("status") == "error":
        error_message = result.get("message", "")
        
        # ClarifyMini エラーか CommitMini エラーかを判定
        if "ClarifyMini" in error_message or "clarify" in error_message.lower():
            error_response = {"message": error_message, "detail": result}
            suggestions = recovery_helper.analyze_clarify_error(
                original_text=req.text,
                error_response=error_response,
                operation=req.operation
            )
            user_message = recovery_helper.generate_user_message(suggestions, error_type="clarify")
            best_action = recovery_helper.get_best_action(suggestions)
            
            result["suggestion"] = user_message
            result["recovery_action"] = best_action
            result["recovery_suggestions"] = [
                {
                    "action": s.action,
                    "message": s.message,
                    "reason": s.reason,
                    "priority": s.priority
                }
                for s in suggestions
            ]
        elif "CommitMini" in error_message or "commit" in error_message.lower():
            error_response = {"message": error_message, "detail": result}
            suggestions = recovery_helper.analyze_commit_error(
                original_text=req.text,
                error_response=error_response,
                operation=req.operation
            )
            user_message = recovery_helper.generate_user_message(suggestions, error_type="commit")
            best_action = recovery_helper.get_best_action(suggestions)
            
            result["suggestion"] = user_message
            result["recovery_action"] = best_action
            result["recovery_suggestions"] = [
                {
                    "action": s.action,
                    "message": s.message,
                    "reason": s.reason,
                    "priority": s.priority
                }
                for s in suggestions
            ]
    
    return result


@router.post("/parallel")
async def commander_parallel(req: ParallelRequest):
    """
    Commander Parallel API: 複数CommitMiniを並列実行し、最適な結果を返す。
    
    Parameters
    ----------
    req : ParallelRequest
        リクエスト（text, operation, max_candidates, max_retries）
    
    Returns
    -------
    Dict[str, Any]
        処理結果
    
    負荷制御（Throttle）が有効な場合、リクエスト数が上限を超えると
    エラーを返す。
    """
    # 負荷制御チェック
    from no_stall_ai.no_stall.commander import check_throttle
    throttle_allowed, throttle_error = check_throttle()
    if not throttle_allowed:
        return {
            "status": "error",
            "message": "throttled",
            "error_type": "throttle",
            "detail": f"Request rate limit exceeded. Please try again later."
        }
    
    return run_parallel_commit_flow(
        text=req.text,
        operation=req.operation,
        max_candidates=req.max_candidates,
        max_retries=req.max_retries,
    )


@router.post("/relay")
async def commander_relay(req: RelayRequest):
    """
    RelayManager 経由で Clarify → Parallel → Meta の順にリレー実行するエンドポイント。
    
    実行前に自動で connectivity_check を実行し、導通エラー時は graceful fallback（Parallel へ回す）。
    各レベルを順に試し、解決したらそこで止めて返す。
    レスポンスには history と resolved_at が含まれ、どのレベルで解決したか確認できる。
    
    ClarifyMini や CommitMini がエラーを返した場合、RecoveryHelper を使用して
    リカバリ提案を含むレスポンスを返す。
    
    負荷制御（Throttle）が有効な場合、リクエスト数が上限を超えると
    エラーを返す。
    """
    # 負荷制御チェック
    from no_stall_ai.no_stall.commander import check_throttle
    throttle_allowed, throttle_error = check_throttle()
    if not throttle_allowed:
        return {
            "status": "error",
            "message": "throttled",
            "error_type": "throttle",
            "detail": f"Request rate limit exceeded. Please try again later.",
            "resolved_at": None,
            "result": None,
            "history": []
        }
    
    # 通常のリレー実行
    result = relay_manager.run(
        text=req.text,
        operation=req.operation,
        max_retries=req.max_retries,
    )
    
    # エラーが発生した場合、RecoveryHelper を使用して提案を追加
    if result.get("status") == "error":
        history = result.get("history", [])
        
        # ClarifyMini エラーを検出
        clarify_error = None
        commit_error = None
        
        for entry in history:
            level = entry.get("level", "")
            if level == "commander.clarify" and entry.get("status") == "error":
                clarify_error = entry.get("detail") or entry.get("error")
            elif level == "commander.parallel" and entry.get("status") == "error":
                commit_error = entry.get("detail") or entry.get("error")
        
        # ClarifyMini エラーの場合
        if clarify_error:
            error_response = clarify_error if isinstance(clarify_error, dict) else {"message": str(clarify_error)}
            suggestions = recovery_helper.analyze_clarify_error(
                original_text=req.text,
                error_response=error_response,
                operation=req.operation
            )
            user_message = recovery_helper.generate_user_message(suggestions, error_type="clarify")
            best_action = recovery_helper.get_best_action(suggestions)
            
            result["suggestion"] = user_message
            result["recovery_action"] = best_action
            result["recovery_suggestions"] = [
                {
                    "action": s.action,
                    "message": s.message,
                    "reason": s.reason,
                    "priority": s.priority
                }
                for s in suggestions
            ]
        
        # CommitMini エラーの場合（Clarify が成功したが Commit が失敗した場合）
        elif commit_error:
            error_response = commit_error if isinstance(commit_error, dict) else {"message": str(commit_error)}
            suggestions = recovery_helper.analyze_commit_error(
                original_text=req.text,
                error_response=error_response,
                operation=req.operation
            )
            user_message = recovery_helper.generate_user_message(suggestions, error_type="commit")
            best_action = recovery_helper.get_best_action(suggestions)
            
            result["suggestion"] = user_message
            result["recovery_action"] = best_action
            result["recovery_suggestions"] = [
                {
                    "action": s.action,
                    "message": s.message,
                    "reason": s.reason,
                    "priority": s.priority
                }
                for s in suggestions
            ]
    
    return result


# ====== ExecutionMini統合 ======
async def call_execution_mini(language: str, code: str, timeout: Optional[float] = None, max_attempts: Optional[int] = None) -> Optional[dict]:
    """
    ExecutionMiniを呼び出してコードを実行
    
    Parameters
    ----------
    language : str
        言語（"python" または "powershell"）
    code : str
        実行するコード
    timeout : Optional[float]
        タイムアウト（秒）
    max_attempts : Optional[int]
        最大試行回数
        
    Returns
    -------
    Optional[dict]
        実行結果（エラー時はNone）
    """
    try:
        execution_url = "http://127.0.0.1:8130/execution/run"
        payload = {
            "language": language,
            "code": code
        }
        if timeout is not None:
            payload["timeout"] = timeout
        if max_attempts is not None:
            payload["max_attempts"] = max_attempts
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(execution_url, json=payload)
            if response.status_code == 200:
                return response.json()
            else:
                print(f"[Commander] ExecutionMini call failed: {response.status_code}")
                return None
    except Exception as e:
        print(f"[Commander] ExecutionMini call error: {e}")
        return None


@router.post("/test_python")
async def commander_test_python(req: ExecutionRequest):
    """
    Pythonコードを実行（ExecutionMini経由）
    
    Parameters
    ----------
    req : ExecutionRequest
        実行リクエスト
        
    Returns
    -------
    dict
        実行結果
    """
    if req.language.lower() != "python":
        return {
            "status": "error",
            "message": f"Invalid language for test_python endpoint: {req.language}"
        }
    
    result = await call_execution_mini(
        language="python",
        code=req.code,
        timeout=req.timeout,
        max_attempts=req.max_attempts
    )
    
    if result:
        return result
    else:
        return {
            "status": "error",
            "message": "ExecutionMini call failed"
        }


@router.post("/test_ps")
async def commander_test_ps(req: ExecutionRequest):
    """
    PowerShellコードを実行（ExecutionMini経由）
    
    Parameters
    ----------
    req : ExecutionRequest
        実行リクエスト
        
    Returns
    -------
    dict
        実行結果
    """
    if req.language.lower() not in ("powershell", "ps", "pwsh"):
        return {
            "status": "error",
            "message": f"Invalid language for test_ps endpoint: {req.language}"
        }
    
    result = await call_execution_mini(
        language="powershell",
        code=req.code,
        timeout=req.timeout,
        max_attempts=req.max_attempts
    )
    
    if result:
        return result
    else:
        return {
            "status": "error",
            "message": "ExecutionMini call failed"
        }


# ====== DevSnapshotMini統合 ======
async def call_snapshot_mini() -> Optional[dict]:
    """
    DevSnapshotMiniを呼び出してスナップショットを生成
    
    Returns
    -------
    Optional[dict]
        スナップショット生成結果（エラー時はNone）
    """
    try:
        snapshot_url = "http://127.0.0.1:8120/snapshot_dev/run"
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(snapshot_url, json={})
            if response.status_code == 200:
                return response.json()
            else:
                print(f"[Commander] SnapshotMini call failed: {response.status_code}")
                return None
    except Exception as e:
        print(f"[Commander] SnapshotMini call error: {e}")
        return None


class AutoMaintainRequest(BaseModel):
    """AutoMaintainerリクエスト"""
    max_new_minis: Optional[int] = 1


@router.post("/auto_maintain")
async def commander_auto_maintain(req: Optional[AutoMaintainRequest] = None):
    """
    AutoMaintainer: 自動メンテナンスサイクルを実行
    
    実行内容:
    - PatternDetect Mini → 改善案取得
    - Commander /improve → Mini生成＆セルフヒール
    - SynergyUpdater → 相性学習
    - MiniEvolutionManager → 進化判定
    - DevSnapshotMini → スナップショット生成
    
    Parameters
    ----------
    req : Optional[AutoMaintainRequest]
        リクエスト（max_new_minis）
        
    Returns
    -------
    dict
        メンテナンス結果レポート
    """
    try:
        max_new_minis = req.max_new_minis if req else 1
        
        report = {
            "suggestions_count": 0,
            "improve_result": {
                "processed": 0,
                "skipped": 0,
                "generated": []
            },
            "synergy_result": {
                "updated_pairs": 0
            },
            "evolution_result": {
                "elite_minis": [],
                "replace_candidates": []
            }
        }
        
        # TODO: 実際のAutoMaintainerロジックを実装
        # 現時点ではスケルトン実装
        
        # スナップショットを生成（AutoMaintainerの最後に実行）
        snapshot = await call_snapshot_mini()
        if snapshot and snapshot.get("status") == "ok":
            report["snapshot"] = snapshot
            # レスポンスにも追加（ユーザーが確認しやすいように）
            return {
                "status": "ok",
                "report": report,
                "snapshot_saved_to": snapshot.get("saved_to"),
                "snapshot_summary": snapshot.get("summary", {})
            }
        
        return {
            "status": "ok",
            "report": report
        }
        
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }


# ====== 動作確認の手順 ======
# Hub は別ターミナルで起動済みとする（uvicorn hub_api:app --port 8100 ...）
#
# Commander API 起動:
#   uvicorn no_stall_ai.no_stall.commander_api:app --host 127.0.0.1 --port 8200 --reload
#
# [1] Connectivity Check のテスト:
#   irm "http://127.0.0.1:8200/commander/connectivity" -Method GET
#
# [2] Health Check（Connectivity統合）のテスト:
#   irm "http://127.0.0.1:8200/commander/health" -Method GET
#
# [3] Relay 実行のテスト:
#   irm "http://127.0.0.1:8200/commander/relay" `
#     -Method POST `
#     -ContentType "application/json" `
#     -Body '{ "text": "昨日AI会議で3つの改善案が出ました。", "operation": "summarize" }'
#
# [4] AutoMaintainer 実行のテスト:
#   $body = @{ max_new_minis = 1 } | ConvertTo-Json
#   irm "http://127.0.0.1:8200/commander/auto_maintain" `
#     -Method POST `
#     -ContentType "application/json" `
#     -Body $body
#
# レスポンスの history と resolved_at を見て、どのレベルで止まったか確認できる。
# Connectivity Check は L0 として実行され、history に記録される。


# ====== Factory Layer Endpoints ======
# Factory Layer統合: TestPyPI/GitHubRelease自動化
from typing import Dict, Any, List
from pydantic import BaseModel as PydanticBaseModel

# Pattern Registryの初期化（Factory Hubで使用）
try:
    from .pattern_registry import PatternRegistry
    pattern_registry = PatternRegistry()
except Exception as e:
    logger.warning(f"[Commander] Pattern Registry not available: {e}")
    pattern_registry = None

# Factory Hubの初期化
try:
    from .factory.factory_hub import FactoryHub
    factory_hub = FactoryHub(base_dir=BASE, pattern_registry=pattern_registry)
    # Factory RouterにFactory Hubを設定
    set_factory_hub(factory_hub)
    
    # ExplorationModeManager を factory_router に登録
    exploration_mode_manager = factory_hub.get_exploration_mode_manager()
    if exploration_mode_manager:
        set_exploration_mode_manager(exploration_mode_manager)
    
    logger.info("[Commander] Factory Hub initialized and registered")
except Exception as e:
    logger.warning(f"[Commander] Factory Hub not available: {e}")
    factory_hub = None

# Factory Scheduler初期化
factory_scheduler = None
if factory_hub:
    try:
        from no_stall_ai.no_stall.factory.scheduler import FactoryScheduler
        factory_scheduler = FactoryScheduler(factory_hub=factory_hub, base_dir=BASE)
        # Factory RouterにFactory Schedulerを設定
        set_factory_scheduler(factory_scheduler)
        
        # 環境変数からスケジュール設定を取得
        weekly_report_enabled = os.getenv("FACTORY_WEEKLY_REPORT_ENABLED", "true").lower() == "true"
        weekly_report_day = int(os.getenv("FACTORY_WEEKLY_REPORT_DAY", "0"))  # 0=Monday
        weekly_report_hour = int(os.getenv("FACTORY_WEEKLY_REPORT_HOUR", "9"))
        weekly_report_minute = int(os.getenv("FACTORY_WEEKLY_REPORT_MINUTE", "0"))
        weekly_report_timezone = os.getenv("FACTORY_WEEKLY_REPORT_TIMEZONE", "UTC")
        
        if weekly_report_enabled:
            factory_scheduler.schedule_weekly_report(
                day_of_week=weekly_report_day,
                hour=weekly_report_hour,
                minute=weekly_report_minute,
                timezone_str=weekly_report_timezone
            )
            logger.info("[Commander] Factory weekly report scheduler enabled")
    except Exception as e:
        logger.warning(f"[Commander] Factory Scheduler not available: {e}")
        factory_scheduler = None


# ====== Factory Layer Request Models ======
class PackageRegisterRequest(PydanticBaseModel):
    """パッケージ登録リクエスト"""
    package_name: str
    package_path: str
    version: str
    description: str
    author: str
    author_email: Optional[str] = None
    repository_url: Optional[str] = None
    target: str = "testpypi"  # "testpypi" | "pypi"
    skip_tests: bool = False
    metadata: Optional[Dict[str, Any]] = {}


class ReleaseRequest(PydanticBaseModel):
    """GitHubリリース作成リクエスト"""
    repository: str
    version: str
    tag_name: Optional[str] = None
    release_title: Optional[str] = None
    changelog: str = "auto"  # "auto" | "file" | "manual"
    changelog_content: Optional[str] = None
    target_commitish: str = "main"
    prerelease: bool = False
    draft: bool = False
    assets: Optional[List[Dict[str, str]]] = []
    auto_increment_version: bool = False


class RegisterAndReleaseRequest(PydanticBaseModel):
    """パッケージ登録とリリース一括リクエスト"""
    package: PackageRegisterRequest
    release: ReleaseRequest
    options: Optional[Dict[str, Any]] = {}


# ====== Factory Layer Endpoints ======
@factory_router.post("/register")
async def factory_register_package(req: PackageRegisterRequest):
    """
    Factory Layer: パッケージをTestPyPI/PyPIに登録
    
    Parameters
    ----------
    req : PackageRegisterRequest
        パッケージ登録リクエスト
    
    Returns
    -------
    Dict[str, Any]
        登録結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.register_package(
            package_name=req.package_name,
            package_path=req.package_path,
            version=req.version,
            description=req.description,
            author=req.author,
            author_email=req.author_email,
            repository_url=req.repository_url,
            target=req.target,
            skip_tests=req.skip_tests,
            metadata=req.metadata
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory register_package error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Package registration failed: {str(e)}",
            "error_type": "registration_error"
        }


@factory_router.post("/release")
async def factory_create_release(req: ReleaseRequest):
    """
    Factory Layer: GitHubリリースを作成
    
    Parameters
    ----------
    req : ReleaseRequest
        リリース作成リクエスト
    
    Returns
    -------
    Dict[str, Any]
        リリース作成結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.create_release(
            repository=req.repository,
            version=req.version,
            tag_name=req.tag_name,
            release_title=req.release_title,
            changelog=req.changelog,
            changelog_content=req.changelog_content,
            target_commitish=req.target_commitish,
            prerelease=req.prerelease,
            draft=req.draft,
            assets=req.assets,
            auto_increment_version=req.auto_increment_version
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory create_release error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Release creation failed: {str(e)}",
            "error_type": "release_error"
        }


@factory_router.post("/register_and_release")
async def factory_register_and_release(req: RegisterAndReleaseRequest):
    """
    Factory Layer: パッケージ登録とGitHubリリースを一括実行
    
    Parameters
    ----------
    req : RegisterAndReleaseRequest
        一括実行リクエスト
    
    Returns
    -------
    Dict[str, Any]
        実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        # パッケージ情報を辞書に変換
        package_dict = req.package.dict()
        release_dict = req.release.dict()
        
        result = factory_hub.register_and_release(
            package=package_dict,
            release=release_dict,
            options=req.options
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory register_and_release error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Register and release failed: {str(e)}",
            "error_type": "combined_operation_error"
        }


@factory_router.get("/status")
async def factory_get_status(
    package_name: Optional[str] = None,
    repository: Optional[str] = None,
    version: Optional[str] = None
):
    """
    Factory Layer: パッケージ・リリースの状態を確認
    
    Parameters
    ----------
    package_name : Optional[str]
        パッケージ名（フィルタ用）
    repository : Optional[str]
        リポジトリ名（フィルタ用）
    version : Optional[str]
        バージョン（フィルタ用）
    
    Returns
    -------
    Dict[str, Any]
        状態情報
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.get_status(
            package_name=package_name,
            repository=repository,
            version=version
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory get_status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Status check failed: {str(e)}",
            "error_type": "status_check_error"
        }


@factory_router.post("/test")
async def factory_run_tests(
    package_path: str,
    test_pattern: str = "test_*.py",
    verbose: bool = False,
    coverage: bool = False
):
    """
    Factory Layer: テストを実行
    
    Parameters
    ----------
    package_path : str
        パッケージのパス（プロジェクトルートからの相対パス）
    test_pattern : str
        テストファイルのパターン
    verbose : bool
        詳細出力するか
    coverage : bool
        カバレッジレポートを生成するか
    
    Returns
    -------
    Dict[str, Any]
        テスト実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.run_tests(
            package_path=package_path,
            test_pattern=test_pattern,
            verbose=verbose,
            coverage=coverage
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory run_tests error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Test execution failed: {str(e)}",
            "error_type": "test_execution_error"
        }


@factory_router.post("/check")
async def factory_check_package(
    package_path: str
):
    """
    Factory Layer: パッケージ整合性チェックを実行
    
    Parameters
    ----------
    package_path : str
        パッケージのパス（プロジェクトルートからの相対パス）
    
    Returns
    -------
    Dict[str, Any]
        チェック結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.run_check(
            package_path=package_path
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory check_package error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Package check failed: {str(e)}",
            "error_type": "package_check_error"
        }


@factory_router.post("/autoversion")
async def factory_auto_version(
    package_path: str,
    since_tag: Optional[str] = None,
    force_type: Optional[str] = None
):
    """
    Factory Layer: バージョン自動更新を実行
    
    Parameters
    ----------
    package_path : str
        パッケージのパス（プロジェクトルートからの相対パス）
    since_tag : Optional[str]
        基準タグ（指定しない場合は最新タグ）
    force_type : Optional[str]
        強制的な変更タイプ（"major" | "minor" | "patch" | None）
    
    Returns
    -------
    Dict[str, Any]
        更新結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.auto_version(
            package_path=package_path,
            since_tag=since_tag,
            force_type=force_type
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory auto_version error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Auto version failed: {str(e)}",
            "error_type": "auto_version_error"
        }


@factory_router.post("/sell")
async def factory_sell_product(
    package_name: str,
    version: str,
    description: str,
    pricing_tiers: Optional[List[Dict[str, Any]]] = None
):
    """
    Factory Layer: 商品を販売登録（Stripe連携）
    
    Parameters
    ----------
    package_name : str
        パッケージ名
    version : str
        バージョン
    description : str
        商品説明
    pricing_tiers : Optional[List[Dict[str, Any]]]
        価格プランリスト
    
    Returns
    -------
    Dict[str, Any]
        販売登録結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.sell_product(
            package_name=package_name,
            version=version,
            description=description,
            pricing_tiers=pricing_tiers
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory sell_product error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Product sale failed: {str(e)}",
            "error_type": "sale_error"
        }


@factory_router.get("/sales")
async def factory_track_sales(
    period_days: int = 30,
    export: bool = True
):
    """
    Factory Layer: 売上追跡を実行
    
    Parameters
    ----------
    period_days : int
        取得期間（日数、デフォルト: 30）
    export : bool
        レポートを出力するか（デフォルト: True）
    
    Returns
    -------
    Dict[str, Any]
        追跡結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.track_sales(
            period_days=period_days,
            export=export
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory track_sales error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Sales tracking failed: {str(e)}",
            "error_type": "tracking_error"
        }


@factory_router.post("/reinvest")
async def factory_reinvest(
    sales_data: Optional[Dict[str, Any]] = None,
    api_cost_ratio: float = 0.2,
    infra_cost_ratio: float = 0.1,
    reinvest_ratio: float = 0.5,
    reserve_ratio: float = 0.3,
    experiment_ratio: float = 0.2
):
    """
    Factory Layer: 自動再投資を実行
    
    Parameters
    ----------
    sales_data : Optional[Dict[str, Any]]
        売上データ（指定しない場合は最新レポートから読み込み）
    api_cost_ratio : float
        API費用の割合（デフォルト: 0.2）
    infra_cost_ratio : float
        インフラ費用の割合（デフォルト: 0.1）
    reinvest_ratio : float
        開発再投資の割合（デフォルト: 0.5）
    reserve_ratio : float
        貯蓄の割合（デフォルト: 0.3）
    experiment_ratio : float
        実験予算の割合（デフォルト: 0.2）
    
    Returns
    -------
    Dict[str, Any]
        再投資結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.reinvest(
            sales_data=sales_data,
            api_cost_ratio=api_cost_ratio,
            infra_cost_ratio=infra_cost_ratio,
            reinvest_ratio=reinvest_ratio,
            reserve_ratio=reserve_ratio,
            experiment_ratio=experiment_ratio
        )
        
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory reinvest error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Auto reinvest failed: {str(e)}",
            "error_type": "reinvest_error"
        }


@factory_router.get("/dashboard")
async def factory_dashboard():
    """
    Factory Layer: ダッシュボードデータを取得
    
    Returns
    -------
    Dict[str, Any]
        ダッシュボードデータ（統計情報、Mini状態、実行履歴など）
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        dashboard_data = factory_hub.get_dashboard_data()
        return dashboard_data
        
    except Exception as e:
        logger.error(f"[Commander] Factory dashboard error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Dashboard data generation failed: {str(e)}",
            "error_type": "dashboard_error"
        }


@factory_router.post("/weekly-report")
async def factory_weekly_report(send_notification: bool = True):
    """
    Factory Layer: 週次経営レポートを生成して通知
    
    Parameters
    ----------
    send_notification : bool
        通知を送信するか（デフォルト: True）
    
    Returns
    -------
    Dict[str, Any]
        レポート生成結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.generate_weekly_report(send_notification=send_notification)
        return result
        
    except Exception as e:
        logger.error(f"[Commander] Factory weekly report error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Weekly report generation failed: {str(e)}",
            "error_type": "report_generation_error"
        }


@factory_router.get("/scheduler/jobs")
async def factory_scheduler_jobs():
    """
    Factory Layer: 登録されているスケジュールジョブの一覧を取得
    
    Returns
    -------
    Dict[str, Any]
        ジョブの一覧
    """
    if not factory_scheduler:
        return {
            "status": "error",
            "message": "Factory Scheduler not available",
            "error_type": "factory_scheduler_not_available",
            "jobs": []
        }
    
    try:
        jobs = factory_scheduler.get_scheduled_jobs()
        return {
            "status": "ok",
            "jobs": jobs,
            "count": len(jobs)
        }
        
    except Exception as e:
        logger.error(f"[Commander] Factory scheduler jobs error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get scheduled jobs: {str(e)}",
            "error_type": "scheduler_error",
            "jobs": []
        }


@factory_router.post("/scheduler/weekly-report")
async def factory_scheduler_weekly_report(
    day_of_week: int = 0,
    hour: int = 9,
    minute: int = 0,
    timezone_str: str = "UTC"
):
    """
    Factory Layer: 週次レポートのスケジュールを設定
    
    Parameters
    ----------
    day_of_week : int
        実行曜日（0=月曜日, 6=日曜日）
    hour : int
        実行時刻（時）
    minute : int
        実行時刻（分）
    timezone_str : str
        タイムゾーン
    
    Returns
    -------
    Dict[str, Any]
        設定結果
    """
    if not factory_scheduler:
        return {
            "status": "error",
            "message": "Factory Scheduler not available",
            "error_type": "factory_scheduler_not_available"
        }
    
    try:
        success = factory_scheduler.schedule_weekly_report(
            day_of_week=day_of_week,
            hour=hour,
            minute=minute,
            timezone_str=timezone_str
        )
        
        if success:
            return {
                "status": "ok",
                "message": "Weekly report scheduled successfully",
                "schedule": {
                    "day_of_week": day_of_week,
                    "hour": hour,
                    "minute": minute,
                    "timezone": timezone_str
                }
            }
        else:
            return {
                "status": "error",
                "message": "Failed to schedule weekly report",
                "error_type": "scheduling_error"
            }
        
    except Exception as e:
        logger.error(f"[Commander] Factory scheduler weekly report error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to schedule weekly report: {str(e)}",
            "error_type": "scheduling_error"
        }
