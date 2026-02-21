"""
Factory Layer API Router
Factory Layerのエンドポイントを定義
"""
from fastapi import APIRouter, Body, Query
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
import logging
from datetime import datetime, timezone

logger = logging.getLogger("factory_router")

# ★ポイント：ここでは prefix を付けない
factory_router = APIRouter(tags=["factory"])

# Factory Hub と Scheduler は外部から注入される
# commander_api.py で設定される
factory_hub = None
factory_scheduler = None
exploration_mode_manager = None


def set_factory_hub(hub):
    """Factory Hubを設定（commander_api.pyから呼び出される）"""
    global factory_hub
    factory_hub = hub


def set_factory_scheduler(scheduler):
    """Factory Schedulerを設定（commander_api.pyから呼び出される）"""
    global factory_scheduler
    factory_scheduler = scheduler


def set_exploration_mode_manager(manager):
    """ExplorationModeManagerを設定（commander_api.pyから呼び出される）"""
    global exploration_mode_manager
    exploration_mode_manager = manager


# ====== 第2層設計エンドポイント ======

@factory_router.post("/deviation/detect")
async def factory_deviation_detect(
    deviation_type: str = Body(...),
    expected: Any = Body(...),
    actual: Any = Body(...),
    context: Optional[Dict[str, Any]] = Body(None),
    next_branch: Optional[str] = Body(None)
):
    """
    ズレ設計: ズレを検出して記録
    
    ズレは失敗じゃなく「イベント」として扱う
    """
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        from .deviation_handler import DeviationType
        handler = factory_hub._get_deviation_handler()
        if not handler:
            return {"status": "error", "message": "DeviationHandler not available"}
        
        dev_type = DeviationType(deviation_type)
        result = handler.detect_deviation(
            dev_type, expected, actual, context, next_branch
        )
        return result
    except Exception as e:
        logger.error(f"[Factory] Deviation detection error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.get("/deviation/stats")
async def factory_deviation_stats():
    """ズレ統計を取得"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_deviation_handler()
        if not handler:
            return {"status": "error", "message": "DeviationHandler not available"}
        
        return handler.get_deviation_stats()
    except Exception as e:
        logger.error(f"[Factory] Deviation stats error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/decision/create")
async def factory_decision_create(
    decision_id: str = Body(...),
    question: str = Body(...),
    decision_type: str = Body("yes_no"),
    options: Optional[List[str]] = Body(None),
    context: Optional[Dict[str, Any]] = Body(None)
):
    """
    疲労設計: 判断を要求（Yes/Noまたは選択肢）
    
    判断回数を削減する設計
    """
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        from .cognitive_load_handler import DecisionType
        handler = factory_hub._get_cognitive_load_handler()
        if not handler:
            return {"status": "error", "message": "CognitiveLoadHandler not available"}
        
        dec_type = DecisionType(decision_type)
        result = handler.create_decision(decision_id, question, dec_type, options, context)
        return result
    except Exception as e:
        logger.error(f"[Factory] Decision creation error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/decision/defer")
async def factory_decision_defer(
    decision_id: str = Body(...),
    reason: Optional[str] = Body(None)
):
    """判断を保留"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_cognitive_load_handler()
        if not handler:
            return {"status": "error", "message": "CognitiveLoadHandler not available"}
        
        return handler.defer_decision(decision_id, reason)
    except Exception as e:
        logger.error(f"[Factory] Decision defer error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/decision/resolve")
async def factory_decision_resolve(
    decision_id: str = Body(...),
    answer: str = Body(...)
):
    """判断を解決"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_cognitive_load_handler()
        if not handler:
            return {"status": "error", "message": "CognitiveLoadHandler not available"}
        
        return handler.resolve_decision(decision_id, answer)
    except Exception as e:
        logger.error(f"[Factory] Decision resolve error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.get("/decision/pending")
async def factory_decision_pending():
    """保留中の判断を取得"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_cognitive_load_handler()
        if not handler:
            return {"status": "error", "message": "CognitiveLoadHandler not available"}
        
        return {"status": "ok", "pending_decisions": handler.get_pending_decisions()}
    except Exception as e:
        logger.error(f"[Factory] Pending decisions error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/exit")
async def factory_exit(
    exit_type: str = Body(...),
    task_id: str = Body(...),
    reason: Optional[str] = Body(None),
    context: Optional[Dict[str, Any]] = Body(None)
):
    """
    終了設計: 終了を記録
    
    「やめる」が失敗にならない設計
    - success: 正常終了（ゴール達成）
    - healthy: 健全終了（今回は無理と判断）
    - temporary: 一時終了（保留）
    """
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        from .exit_handler import ExitType
        handler = factory_hub._get_exit_handler()
        if not handler:
            return {"status": "error", "message": "ExitHandler not available"}
        
        exit_type_enum = ExitType(exit_type)
        return handler.exit(exit_type_enum, task_id, reason, context)
    except Exception as e:
        logger.error(f"[Factory] Exit error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/observability/stop-reason")
async def factory_observability_stop_reason(
    reason: str = Body(...),
    context: Optional[Dict[str, Any]] = Body(None)
):
    """観測設計: STOP理由を記録"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_observability_handler()
        if not handler:
            return {"status": "error", "message": "ObservabilityHandler not available"}
        
        handler.record_stop_reason(reason, context)
        return {"status": "ok", "message": "Stop reason recorded"}
    except Exception as e:
        logger.error(f"[Factory] Observability stop reason error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.get("/observability/weak-points")
async def factory_observability_weak_points():
    """
    観測設計: 弱いポイントを分析
    
    ログは監視じゃなく"進化材料"
    """
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_observability_handler()
        if not handler:
            return {"status": "error", "message": "ObservabilityHandler not available"}
        
        return handler.get_weak_points()
    except Exception as e:
        logger.error(f"[Factory] Observability weak points error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/observability/export")
async def factory_observability_export():
    """進化材料をエクスポート"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_observability_handler()
        if not handler:
            return {"status": "error", "message": "ObservabilityHandler not available"}
        
        export_path = handler.export_evolution_materials()
        return {
            "status": "ok",
            "export_path": str(export_path),
            "message": "Evolution materials exported"
        }
    except Exception as e:
        logger.error(f"[Factory] Observability export error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/responsibility/model")
async def factory_responsibility_model(
    task_id: str = Body(...),
    question: str = Body(...),
    context: Optional[Dict[str, Any]] = Body(None)
):
    """責任分離設計: モデルに考える・提案させる"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_responsibility_handler()
        if not handler:
            return {"status": "error", "message": "ResponsibilityHandler not available"}
        
        return handler.model_thinks(task_id, question, context)
    except Exception as e:
        logger.error(f"[Factory] Responsibility model error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/responsibility/nostall")
async def factory_responsibility_nostall(
    task_id: str = Body(...),
    control_action: str = Body(...),  # "stop", "proceed", "reposition"
    context: Optional[Dict[str, Any]] = Body(None)
):
    """責任分離設計: NoStallに止める・進める・配置を変えさせる"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_responsibility_handler()
        if not handler:
            return {"status": "error", "message": "ResponsibilityHandler not available"}
        
        return handler.nostall_controls(task_id, control_action, context)
    except Exception as e:
        logger.error(f"[Factory] Responsibility nostall error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/responsibility/human")
async def factory_responsibility_human(
    task_id: str = Body(...),
    decision: str = Body(...),
    context: Optional[Dict[str, Any]] = Body(None)
):
    """責任分離設計: 人間に最終決定させる（必要な時だけ）"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_responsibility_handler()
        if not handler:
            return {"status": "error", "message": "ResponsibilityHandler not available"}
        
        return handler.human_decides(task_id, decision, context)
    except Exception as e:
        logger.error(f"[Factory] Responsibility human error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.get("/responsibility/summary/{task_id}")
async def factory_responsibility_summary(task_id: str):
    """タスクの責任分離サマリーを取得"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_responsibility_handler()
        if not handler:
            return {"status": "error", "message": "ResponsibilityHandler not available"}
        
        return handler.get_responsibility_summary(task_id)
    except Exception as e:
        logger.error(f"[Factory] Responsibility summary error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/granularity/create")
async def factory_granularity_create(
    task_id: str = Body(...),
    custom_checkpoints: Optional[List[Dict[str, Any]]] = Body(None)
):
    """
    粒度設計: タスクのチェックポイントを作成
    
    粒度 = 「1判断・1成果・1セッション」
    """
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_granularity_handler()
        if not handler:
            return {"status": "error", "message": "GranularityHandler not available"}
        
        return handler.create_task_checkpoints(task_id, custom_checkpoints)
    except Exception as e:
        logger.error(f"[Factory] Granularity create error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/granularity/start")
async def factory_granularity_start(
    task_id: str = Body(...),
    checkpoint_id: str = Body(...)
):
    """チェックポイントを開始"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_granularity_handler()
        if not handler:
            return {"status": "error", "message": "GranularityHandler not available"}
        
        return handler.start_checkpoint(task_id, checkpoint_id)
    except Exception as e:
        logger.error(f"[Factory] Granularity start error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/granularity/complete")
async def factory_granularity_complete(
    task_id: str = Body(...),
    checkpoint_id: str = Body(...),
    decision: str = Body(...),  # "yes", "no", "defer"
    deliverable: Optional[str] = Body(None)
):
    """チェックポイントを完了（Yes/No/保留）"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_granularity_handler()
        if not handler:
            return {"status": "error", "message": "GranularityHandler not available"}
        
        return handler.complete_checkpoint(task_id, checkpoint_id, decision, deliverable)
    except Exception as e:
        logger.error(f"[Factory] Granularity complete error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.post("/granularity/position")
async def factory_granularity_position(
    task_id: str = Body(...),
    checkpoint_id: str = Body(...),
    position: str = Body(...),
    next_options: List[str] = Body(...)
):
    """チェックポイントの位置を記録（失敗時）"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_granularity_handler()
        if not handler:
            return {"status": "error", "message": "GranularityHandler not available"}
        
        return handler.record_checkpoint_position(task_id, checkpoint_id, position, next_options)
    except Exception as e:
        logger.error(f"[Factory] Granularity position error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


@factory_router.get("/granularity/status/{task_id}")
async def factory_granularity_status(task_id: str):
    """タスクの状態を取得"""
    if not factory_hub:
        return {"status": "error", "message": "Factory Hub not available"}
    
    try:
        handler = factory_hub._get_granularity_handler()
        if not handler:
            return {"status": "error", "message": "GranularityHandler not available"}
        
        return handler.get_task_status(task_id)
    except Exception as e:
        logger.error(f"[Factory] Granularity status error: {e}", exc_info=True)
        return {"status": "error", "message": str(e)}


# ====== Factory Layer Endpoints ======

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
        logger.error(f"[Factory] get_status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Status check failed: {str(e)}",
            "error_type": "status_check_error"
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
        logger.error(f"[Factory] dashboard error: {e}", exc_info=True)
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
        logger.error(f"[Factory] weekly report error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Weekly report generation failed: {str(e)}",
            "error_type": "report_generation_error"
        }


@factory_router.post("/loop-heal/auto-start")
async def factory_loop_heal_auto_start(
    interval_seconds: int = Query(60, description="実行間隔（秒）"),
    max_iterations: int = Query(1, description="各実行の最大反復回数"),
    skip_tests: bool = Query(True, description="テスト実行をスキップする")
):
    """
    Factory Layer: LoopHeal自動実行を開始（自律ループモード）
    
    Parameters
    ----------
    interval_seconds : int
        実行間隔（秒、デフォルト: 60）
    max_iterations : int
        各実行の最大反復回数（デフォルト: 1）
    skip_tests : bool
        テスト実行をスキップする（デフォルト: True）
    
    Returns
    -------
    Dict[str, Any]
        開始結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    if not factory_scheduler:
        return {
            "status": "error",
            "message": "Factory Scheduler not available",
            "error_type": "factory_scheduler_not_available"
        }
    
    try:
        success = factory_scheduler.schedule_loop_heal_auto(
            interval_seconds=interval_seconds,
            max_iterations=max_iterations,
            skip_tests=skip_tests
        )
        
        if success:
            return {
                "status": "ok",
                "message": f"LoopHeal auto-execution started: every {interval_seconds}s",
                "interval_seconds": interval_seconds,
                "max_iterations": max_iterations,
                "skip_tests": skip_tests
            }
        else:
            return {
                "status": "error",
                "message": "Failed to start LoopHeal auto-execution (scheduler returned False)",
                "error_type": "scheduler_returned_false"
            }
    except Exception as e:
        error_msg = str(e)
        logger.error(f"[FactoryRouter] loop_heal_auto_start error: {error_msg}", exc_info=True)
        print(f"[FactoryRouter] ❌ LoopHeal自動実行開始エラー: {error_msg}")
        return {
            "status": "error",
            "message": f"Failed to start auto-execution: {error_msg}",
            "error_type": "auto_start_error",
            "error_details": {
                "exception_type": type(e).__name__,
                "exception_message": error_msg
            }
        }


@factory_router.post("/loop-heal/auto-stop")
async def factory_loop_heal_auto_stop():
    """
    Factory Layer: LoopHeal自動実行を停止
    
    Returns
    -------
    Dict[str, Any]
        停止結果
    """
    if not factory_scheduler:
        return {
            "status": "error",
            "message": "Factory Scheduler not available",
            "error_type": "factory_scheduler_not_available"
        }
    
    try:
        success = factory_scheduler.remove_job("loop_heal_auto")
        
        if success:
            return {
                "status": "ok",
                "message": "LoopHeal auto-execution stopped"
            }
        else:
            return {
                "status": "error",
                "message": "Failed to stop LoopHeal auto-execution (job not found)"
            }
    except Exception as e:
        logger.error(f"[FactoryRouter] loop_heal_auto_stop error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to stop auto-execution: {str(e)}",
            "error_type": "auto_stop_error"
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
        logger.error(f"[Factory] scheduler jobs error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get scheduled jobs: {str(e)}",
            "error_type": "scheduler_error",
            "jobs": []
        }


@factory_router.post("/check")
async def factory_check_package(
    request: Dict[str, Any] = Body(...)
):
    package_path = request.get("package_path")
    if not package_path:
        return {
            "status": "error",
            "message": "package_path is required",
            "error_type": "validation_error"
        }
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
        logger.error(f"[Factory] check_package error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Package check failed: {str(e)}",
            "error_type": "package_check_error"
        }


@factory_router.post("/autoversion")
async def factory_auto_version(
    request: Dict[str, Any] = Body(...)
):
    package_path = request.get("package_path")
    if not package_path:
        return {
            "status": "error",
            "message": "package_path is required",
            "error_type": "validation_error"
        }
    since_tag = request.get("since_tag")
    force_type = request.get("force_type")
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
        logger.error(f"[Factory] auto_version error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Auto version failed: {str(e)}",
            "error_type": "auto_version_error"
        }


@factory_router.post("/auto-heal")
async def factory_auto_heal(
    request: Dict[str, Any] = Body(...)
):
    """
    Factory Layer: 自己修復を実行
    
    Parameters
    ----------
    request : Dict[str, Any]
        リクエストボディ（log_content, test_results を含む）
    
    Returns
    -------
    Dict[str, Any]
        修復実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    log_content = request.get("log_content", "")
    test_results = request.get("test_results")
    
    try:
        result = factory_hub.auto_heal(
            log_content=log_content,
            test_results=test_results
        )
        return result
    except Exception as e:
        logger.error(f"[Factory] auto_heal error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Auto heal failed: {str(e)}",
            "error_type": "auto_heal_error"
        }


@factory_router.post("/auto-heal/preventive")
async def factory_auto_heal_preventive():
    """
    Factory Layer: 予防的な診断チェックを実行
    
    Returns
    -------
    Dict[str, Any]
        診断結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        auto_heal_mini = factory_hub._get_auto_heal_mini()
        if not auto_heal_mini:
            return {
                "status": "error",
                "message": "AutoHealMini not available",
                "error_type": "mini_not_available"
            }
        
        result = auto_heal_mini.run_preventive_check()
        return result
    except Exception as e:
        logger.error(f"[Factory] auto_heal_preventive error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Preventive check failed: {str(e)}",
            "error_type": "preventive_check_error"
        }


@factory_router.post("/meta-recovery")
async def factory_meta_recovery():
    """
    Factory Layer: メタ復旧を実行（Commander協調復旧）
    
    Returns
    -------
    Dict[str, Any]
        メタ復旧の実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.meta_recovery_coordinate()
        return result
    except Exception as e:
        logger.error(f"[Factory] meta_recovery error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Meta recovery failed: {str(e)}",
            "error_type": "meta_recovery_error"
        }


@factory_router.get("/elo-rankings")
async def factory_elo_rankings():
    """
    Factory Layer: ELOランキングを取得
    
    Returns
    -------
    Dict[str, Any]
        ELOランキング
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.get_elo_rankings()
        return result
    except Exception as e:
        logger.error(f"[Factory] elo_rankings error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get ELO rankings: {str(e)}",
            "error_type": "elo_rankings_error"
        }


@factory_router.post("/restart-commander")
async def factory_restart_commander(force: bool = False, wait_for_health: bool = True):
    """
    Factory Layer: Commander APIを再起動
    
    Parameters
    ----------
    force : bool
        強制停止するか（デフォルト: False）
    wait_for_health : bool
        再起動後に健康チェックを待つか（デフォルト: True）
    
    Returns
    -------
    Dict[str, Any]
        再起動結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.restart_commander(force=force, wait_for_health=wait_for_health)
        return result
    except Exception as e:
        logger.error(f"[Factory] restart_commander error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Restart failed: {str(e)}",
            "error_type": "restart_error"
        }


@factory_router.get("/restart-status")
async def factory_restart_status():
    """
    Factory Layer: AutoRestartMiniの状態を取得
    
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
        result = factory_hub.get_restart_status()
        return result
    except Exception as e:
        logger.error(f"[Factory] restart_status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Status check failed: {str(e)}",
            "error_type": "restart_status_error"
        }


@factory_router.post("/self-test")
async def factory_self_test(
    test_patterns: Optional[List[str]] = None,
    timeout_per_test: Optional[float] = None
):
    """
    Factory Layer: 自己検証テストを実行
    
    Parameters
    ----------
    test_patterns : Optional[List[str]]
        実行するテストパターン（Noneの場合はすべて実行）
    timeout_per_test : Optional[float]
        テストあたりのタイムアウト（秒）
    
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
        result = factory_hub.run_self_tests(
            test_patterns=test_patterns,
            timeout_per_test=timeout_per_test
        )
        return result
    except Exception as e:
        logger.error(f"[Factory] self_test error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Self test failed: {str(e)}",
            "error_type": "self_test_error"
        }


@factory_router.post("/restart-and-test")
async def factory_restart_and_test(
    force_restart: bool = False,
    test_patterns: Optional[List[str]] = None,
    wait_for_health: bool = True
):
    """
    Factory Layer: 再起動→テストの統合ループを実行
    
    Parameters
    ----------
    force_restart : bool
        強制再起動するか（デフォルト: False）
    test_patterns : Optional[List[str]]
        実行するテストパターン（Noneの場合はすべて実行）
    wait_for_health : bool
        再起動後に健康チェックを待つか（デフォルト: True）
    
    Returns
    -------
    Dict[str, Any]
        再起動→テストの実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.restart_and_test(
            force_restart=force_restart,
            test_patterns=test_patterns,
            wait_for_health=wait_for_health
        )
        return result
    except Exception as e:
        logger.error(f"[Factory] restart_and_test error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Restart→Test loop failed: {str(e)}",
            "error_type": "restart_and_test_error"
        }


@factory_router.post("/loop-heal")
async def factory_loop_heal(
    max_iterations: int = Query(3, description="最大反復回数"),
    async_mode: bool = Query(False, description="非同期実行モード（バックグラウンド実行）"),
    skip_tests: bool = Query(False, description="テスト実行をスキップする（デバッグ用）")
):
    """
    Factory Layer: PDCA自動化ループを実行
    
    Parameters
    ----------
    max_iterations : int
        最大反復回数（デフォルト: 3）
    async_mode : bool
        非同期実行モード（True: バックグラウンド実行、False: 同期待ち）
    
    Returns
    -------
    Dict[str, Any]
        PDCAループ実行結果 or ジョブ情報（async_mode=Trueの場合）
    """
    if not factory_hub:
        logger.error("[FactoryRouter] Factory Hub not available for loop-heal")
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        # 非同期モードの場合
        if async_mode:
            logger.info(f"[FactoryRouter] Starting loop-heal in async mode with max_iterations={max_iterations}, skip_tests={skip_tests}")
            job_id = factory_hub.run_loop_heal_background(
                test_patterns=None,  # 現在は固定でNone（将来拡張可能）
                max_iterations=max_iterations,
                skip_tests=skip_tests
            )
            
            return {
                "status": "started",
                "job_id": job_id,
                "async_mode": True,
                "message": f"Loop-heal job started in background. Use /api/factory/loop-heal/status/{job_id} to check status."
            }
        
        # 同期モード（従来通り）
        logger.info(f"[FactoryRouter] Starting loop-heal (sync mode) with max_iterations={max_iterations}, skip_tests={skip_tests}")
        result = factory_hub.run_loop_heal(
            test_patterns=None,  # 現在は固定でNone（将来拡張可能）
            max_iterations=max_iterations,
            skip_tests=skip_tests
        )
        
        if result is None:
            logger.error("[FactoryRouter] run_loop_heal returned None")
            return {
                "status": "error",
                "message": "run_loop_heal returned None",
                "error_type": "unexpected_none_result"
            }
        
        logger.info(f"[FactoryRouter] loop-heal completed, status={result.get('status', 'unknown')}")
        return result
        
    except Exception as e:
        logger.error(f"[FactoryRouter] loop_heal error: {e}", exc_info=True)
        import traceback
        logger.error(f"[FactoryRouter] Traceback: {traceback.format_exc()}")
        return {
            "status": "error",
            "message": f"Loop heal failed: {str(e)}",
            "error_type": "loop_heal_error"
        }


@factory_router.get("/loop-heal/status/{job_id}")
async def factory_loop_heal_status(job_id: str):
    """
    Factory Layer: バックグラウンドLoopHealジョブの状態を取得
    
    Parameters
    ----------
    job_id : str
        ジョブID
    
    Returns
    -------
    Dict[str, Any]
        ジョブ状態
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        job_status = factory_hub.get_loop_heal_status(job_id)
        
        if job_status is None:
            return {
                "status": "error",
                "message": f"Job {job_id} not found",
                "error_type": "job_not_found"
            }
        
        return job_status
        
    except Exception as e:
        logger.error(f"[FactoryRouter] get_loop_heal_status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get job status: {str(e)}",
            "error_type": "status_check_error"
        }


@factory_router.post("/elo-freeze")
async def factory_elo_freeze(
    request: Dict[str, Any] = Body(...)
):
    """
    Factory Layer: ELOスコアを固定（Adaptive ELO Freeze）
    
    Parameters
    ----------
    request : Dict[str, Any]
        リクエストボディ（mini_name, elo_value を含む）
    
    Returns
    -------
    Dict[str, Any]
        Freeze実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    mini_name = request.get("mini_name")
    elo_value = request.get("elo_value")
    
    if not mini_name:
        return {
            "status": "error",
            "message": "mini_name is required",
            "error_type": "validation_error"
        }
    
    try:
        result = factory_hub.freeze_elo(mini_name, elo_value)
        return result
    except Exception as e:
        logger.error(f"[Factory] elo_freeze error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"ELO freeze failed: {str(e)}",
            "error_type": "elo_freeze_error"
        }


@factory_router.post("/elo-unfreeze")
async def factory_elo_unfreeze(
    request: Dict[str, Any] = Body(...)
):
    """
    Factory Layer: ELOスコア固定を解除
    
    Parameters
    ----------
    request : Dict[str, Any]
        リクエストボディ（mini_name を含む）
    
    Returns
    -------
    Dict[str, Any]
        Unfreeze実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    mini_name = request.get("mini_name")
    
    if not mini_name:
        return {
            "status": "error",
            "message": "mini_name is required",
            "error_type": "validation_error"
        }
    
    try:
        result = factory_hub.unfreeze_elo(mini_name)
        return result
    except Exception as e:
        logger.error(f"[Factory] elo_unfreeze error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"ELO unfreeze failed: {str(e)}",
            "error_type": "elo_unfreeze_error"
        }


@factory_router.get("/elo-freeze-status")
async def factory_elo_freeze_status():
    """
    Factory Layer: ELO Freeze状態を取得
    
    Returns
    -------
    Dict[str, Any]
        Freeze状態情報
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.get_elo_freeze_status()
        return result
    except Exception as e:
        logger.error(f"[Factory] elo_freeze_status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get freeze status: {str(e)}",
            "error_type": "elo_freeze_status_error"
        }


@factory_router.post("/batch-loop")
async def factory_batch_loop(
    request: Dict[str, Any] = Body(default={})
):
    """
    Factory Layer: バッチループを実行（Mini量産ループ、非同期）
    
    Parameters
    ----------
    request : Dict[str, Any]
        リクエストボディ（max_iterations, batch_size, interval_seconds, stop_on_error を含む）
    
    Returns
    -------
    Dict[str, Any]
        バッチループ開始結果（即座に返す、バックグラウンド実行）
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    max_iterations = request.get("max_iterations")
    batch_size = request.get("batch_size", 1)
    interval_seconds = request.get("interval_seconds", 60.0)
    stop_on_error = request.get("stop_on_error", False)
    
    try:
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        
        # バックグラウンドで実行（タイムアウトを避けるため）
        executor = ThreadPoolExecutor(max_workers=1)
        loop = asyncio.get_event_loop()
        
        # 非同期で実行
        result = await loop.run_in_executor(
            executor,
            factory_hub.run_batch_loop,
            max_iterations,
            batch_size,
            interval_seconds,
            stop_on_error
        )
        
        return result
    except Exception as e:
        logger.error(f"[Factory] batch_loop error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Batch loop failed: {str(e)}",
            "error_type": "batch_loop_error"
        }


@factory_router.post("/batch-cycle")
async def factory_batch_cycle(
    async_mode: bool = Query(default=False)
):
    """
    Factory Layer: バッチサイクルを1回実行
    
    Parameters
    ----------
    async_mode : bool
        非同期モード（Trueの場合、即座にレスポンスを返してバックグラウンド実行）
    
    Returns
    -------
    Dict[str, Any]
        バッチサイクル実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        import asyncio
        from concurrent.futures import ThreadPoolExecutor
        
        if async_mode:
            # 非同期モード: 即座にレスポンスを返してバックグラウンド実行
            executor = ThreadPoolExecutor(max_workers=1)
            loop = asyncio.get_event_loop()
            loop.run_in_executor(executor, factory_hub.run_batch_cycle)
            
            return {
                "status": "started",
                "message": "Batch cycle started in background",
                "async_mode": True
            }
        
        # 同期モード: 実行完了まで待つ（ThreadPoolでタイムアウトを回避）
        executor = ThreadPoolExecutor(max_workers=1)
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(executor, factory_hub.run_batch_cycle)
        return result
    except Exception as e:
        logger.error(f"[Factory] batch_cycle error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Batch cycle failed: {str(e)}",
            "error_type": "batch_cycle_error"
        }


@factory_router.get("/batch-status")
async def factory_batch_status():
    """
    Factory Layer: バッチシステムの状態を取得
    
    Returns
    -------
    Dict[str, Any]
        バッチシステム状態
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.get_batch_status()
        return result
    except Exception as e:
        logger.error(f"[Factory] batch_status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get batch status: {str(e)}",
            "error_type": "batch_status_error"
        }


@factory_router.get("/optimizer-status")
async def factory_optimizer_status():
    """
    Factory Layer: Batch Optimizer（Factory Batch v2）の状態を取得
    
    Returns
    -------
    Dict[str, Any]
        Optimizer状態情報
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.get_optimizer_status()
        return result
    except Exception as e:
        logger.error(f"[Factory] optimizer_status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get optimizer status: {str(e)}",
            "error_type": "optimizer_status_error"
        }


@factory_router.post("/restart-test-and-heal")
async def factory_restart_test_and_heal(
    force_restart: bool = False,
    test_patterns: Optional[List[str]] = None,
    wait_for_health: bool = True,
    max_pdca_iterations: int = 3
):
    """
    Factory Layer: 完全自律ループ（再起動→テスト→PDCA改善）を実行
    
    Parameters
    ----------
    force_restart : bool
        強制再起動するか（デフォルト: False）
    test_patterns : Optional[List[str]]
        実行するテストパターン（Noneの場合はすべて実行）
    wait_for_health : bool
        再起動後に健康チェックを待つか（デフォルト: True）
    max_pdca_iterations : int
        PDCAループの最大反復回数（デフォルト: 3）
    
    Returns
    -------
    Dict[str, Any]
        完全自律ループ実行結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.restart_test_and_heal(
            force_restart=force_restart,
            test_patterns=test_patterns,
            wait_for_health=wait_for_health,
            max_pdca_iterations=max_pdca_iterations
        )
        return result
    except Exception as e:
        logger.error(f"[Factory] restart_test_and_heal error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Restart→Test→Heal loop failed: {str(e)}",
            "error_type": "restart_test_and_heal_error"
        }


@factory_router.get("/summary-viewer")
async def factory_summary_viewer():
    """
    Factory Layer: Factory Summary Viewer データを取得
    
    Factory Summary JSONを読み込んで、Viewer用のデータを返す。
    Commander Dashboardに統合可能な形式で提供。
    
    Returns
    -------
    Dict[str, Any]
        Factory Summary Viewer データ
        - summary: Factory Summary JSONの全内容
        - version: バージョン情報
        - status: ステータス情報
        - statistics: 統計情報
        - components: コンポーネント情報
        - milestones: マイルストーン情報
    """
    from pathlib import Path
    import json
    
    try:
        # Factory Summary JSONのパスを取得
        # factory_router.py は no_stall/factory/ にあるので、
        # プロジェクトルートは parents[2]
        base_dir = Path(__file__).resolve().parents[2]
        summary_path = base_dir / "docs" / "factory_summary_meta_heal.json"
        
        if not summary_path.exists():
            return {
                "status": "error",
                "message": f"Factory Summary not found: {summary_path}",
                "error_type": "file_not_found",
                "summary": None
            }
        
        # JSONを読み込む
        with open(summary_path, "r", encoding="utf-8") as f:
            summary = json.load(f)
        
        # Viewer用に整形
        return {
            "status": "ok",
            "summary": summary,
            "version": summary.get("version", "unknown"),
            "release_date": summary.get("release_date", "unknown"),
            "status": summary.get("status", "unknown"),
            "statistics": summary.get("final_statistics", {}),
            "components": summary.get("factory_components", {}),
            "milestones": summary.get("milestones", []),
            "api_endpoints": summary.get("api_endpoints", {}),
            "test_coverage": summary.get("test_coverage", {}),
            "environment_noise_handling": summary.get("environment_noise_handling", {}),
            "loaded_at": datetime.now(timezone.utc).isoformat()
        }
    
    except Exception as e:
        logger.error(f"[Factory] summary_viewer error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to load Factory Summary: {str(e)}",
            "error_type": "load_error",
            "summary": None
        }


# ====== Config Management Endpoints (Phase 1: Config Reload) ======

@factory_router.post("/config/reload")
async def factory_config_reload():
    """
    Factory Layer: 設定を再読み込み
    
    設定ファイルを再読み込みし、WatchDog / LoopHeal / Scheduler などの
    パラメータを動的に更新する（再起動不要）
    
    Returns
    -------
    Dict[str, Any]
        リロード結果
        - status: ステータス（"ok" or "error"）
        - config_loaded_at: 設定読み込み時刻
        - applied_changes: 適用された変更のリスト
        - factory_config: Factory Layer設定
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.reload_config()
        return result
    except Exception as e:
        logger.error(f"[Factory] config reload error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Config reload failed: {str(e)}",
            "error_type": "config_reload_error"
        }


@factory_router.get("/config/status")
async def factory_config_status():
    """
    Factory Layer: 設定管理の状態を取得
    
    Returns
    -------
    Dict[str, Any]
        設定状態
        - status: ステータス
        - config_file: 設定ファイルパス
        - config_format: 設定ファイル形式（yaml/json）
        - config_exists: 設定ファイルが存在するか
        - config_loaded_at: 最終読み込み時刻
        - factory_config: Factory Layer設定
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.get_config_status()
        return result
    except Exception as e:
        logger.error(f"[Factory] config status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get config status: {str(e)}",
            "error_type": "config_status_error"
        }


# ====== Exploration Mode Endpoints (Phase 2: 探索モード) ======

@factory_router.post("/exploration-mode/set")
async def factory_exploration_mode_set(mode: str, apply_immediately: bool = True):
    """
    Factory Layer: 探索モードを設定
    
    Parameters
    ----------
    mode : str
        モード（"safe", "aggressive", "hybrid"）
    apply_immediately : bool
        即座に適用するか（デフォルト: True）
    
    Returns
    -------
    Dict[str, Any]
        設定結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    if mode not in ["safe", "aggressive", "hybrid"]:
        return {
            "status": "error",
            "message": f"Invalid mode: {mode}. Must be 'safe', 'aggressive', or 'hybrid'",
            "error_type": "invalid_mode"
        }
    
    try:
        result = factory_hub.set_exploration_mode(mode, apply_immediately=apply_immediately)
        return result
    except Exception as e:
        logger.error(f"[Factory] exploration mode set error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to set exploration mode: {str(e)}",
            "error_type": "exploration_mode_set_error"
        }


@factory_router.get("/exploration-mode/status")
async def factory_exploration_mode_status():
    """
    Factory Layer: 探索モードの状態を取得
    
    Returns
    -------
    Dict[str, Any]
        探索モード状態
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        result = factory_hub.get_exploration_mode_status()
        return result
    except Exception as e:
        logger.error(f"[Factory] exploration mode status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get exploration mode status: {str(e)}",
            "error_type": "exploration_mode_status_error"
        }


@factory_router.get("/exploration-mode/history")
async def factory_exploration_mode_history(limit: Optional[int] = 50):
    """
    Factory Layer: 探索モード切替履歴を取得（JSONL）
    
    Parameters
    ----------
    limit : Optional[int]
        取得件数上限（デフォルト: 50）
    
    Returns
    -------
    Dict[str, Any]
        切替履歴リスト
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        exploration_manager = factory_hub.get_exploration_mode_manager()
        if not exploration_manager:
            return {
                "status": "error",
                "message": "ExplorationModeManager not available",
                "error_type": "exploration_mode_manager_not_available"
            }
        
        history_file = exploration_manager.history_file
        if not history_file or not history_file.exists():
            return {
                "status": "ok",
                "history": [],
                "count": 0,
                "message": "History file not found"
            }
        
        # JSONLファイルを読み込み
        import json
        history_records = []
        
        with open(history_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    try:
                        record = json.loads(line)
                        history_records.append(record)
                    except json.JSONDecodeError:
                        continue  # 不正な行はスキップ
        
        # 新しい順にソート（timestamp降順）
        history_records.sort(
            key=lambda x: x.get("timestamp", ""),
            reverse=True
        )
        
        # 件数制限
        if limit:
            history_records = history_records[:limit]
        
        return {
            "status": "ok",
            "history": history_records,
            "count": len(history_records),
            "total_records": len(history_records)  # 制限前の全件数（将来用）
        }
        
    except Exception as e:
        logger.error(f"[Factory] exploration mode history error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get exploration mode history: {str(e)}",
            "error_type": "exploration_mode_history_error"
        }


@factory_router.get("/exploration-mode/performance-summary")
async def factory_exploration_mode_performance_summary(limit: Optional[int] = 50):
    """
    Factory Layer: 人格別パフォーマンスサマリを取得
    
    Parameters
    ----------
    limit : Optional[int]
        集計対象の履歴件数上限（デフォルト: 50）
    
    Returns
    -------
    Dict[str, Any]
        人格別パフォーマンスサマリ
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        exploration_manager = factory_hub.get_exploration_mode_manager()
        if not exploration_manager:
            return {
                "status": "error",
                "message": "ExplorationModeManager not available",
                "error_type": "exploration_mode_manager_not_available"
            }
        
        summary = exploration_manager.get_persona_performance_summary(limit=limit)
        return summary
        
    except Exception as e:
        logger.error(f"[Factory] exploration mode performance summary error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get performance summary: {str(e)}",
            "error_type": "exploration_mode_performance_summary_error"
        }


@factory_router.get("/exploration-mode/switch-reason-analysis")
async def factory_exploration_mode_switch_reason_analysis(limit: Optional[int] = 50):
    """
    Factory Layer: switch_reason別の正答率分析を取得
    
    Parameters
    ----------
    limit : Optional[int]
        集計対象の履歴件数上限（デフォルト: 50）
    
    Returns
    -------
    Dict[str, Any]
        switch_reason別分析結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        exploration_manager = factory_hub.get_exploration_mode_manager()
        if not exploration_manager:
            return {
                "status": "error",
                "message": "ExplorationModeManager not available",
                "error_type": "exploration_mode_manager_not_available"
            }
        
        analysis = exploration_manager.get_switch_reason_analysis(limit=limit)
        return analysis
        
    except Exception as e:
        logger.error(f"[Factory] switch reason analysis error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get switch reason analysis: {str(e)}",
            "error_type": "switch_reason_analysis_error"
        }


@factory_router.post("/exploration-mode/auto-tune")
async def factory_exploration_mode_auto_tune(adjustment_rate: float = 0.1):
    """
    Factory Layer: 判断理由の精度に基づいて閾値を自動調整
    
    Parameters
    ----------
    adjustment_rate : float
        調整率（デフォルト: 0.1 = 10%）
    
    Returns
    -------
    Dict[str, Any]
        調整結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        exploration_manager = factory_hub.get_exploration_mode_manager()
        if not exploration_manager:
            return {
                "status": "error",
                "message": "ExplorationModeManager not available",
                "error_type": "exploration_mode_manager_not_available"
            }
        
        result = exploration_manager.auto_tune_thresholds(adjustment_rate=adjustment_rate)
        return result
        
    except Exception as e:
        logger.error(f"[Factory] auto-tune error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to auto-tune: {str(e)}",
            "error_type": "auto_tune_error"
        }


@factory_router.get("/exploration-mode/tuning-status")
async def factory_exploration_mode_tuning_status():
    """
    Factory Layer: チューニング状態を取得
    
    Returns
    -------
    Dict[str, Any]
        チューニング状態
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        exploration_manager = factory_hub.get_exploration_mode_manager()
        if not exploration_manager:
            return {
                "status": "error",
                "message": "ExplorationModeManager not available",
                "error_type": "exploration_mode_manager_not_available"
            }
        
        status = exploration_manager.get_tuning_status()
        return {
            "status": "ok",
            **status
        }
        
    except Exception as e:
        logger.error(f"[Factory] tuning status error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get tuning status: {str(e)}",
            "error_type": "tuning_status_error"
        }


@factory_router.get("/exploration-mode/learning-curve")
async def factory_exploration_mode_learning_curve(reason_key: Optional[str] = None):
    """
    Factory Layer: 学習曲線データを取得
    
    Parameters
    ----------
    reason_key : Optional[str]
        特定の理由キーでフィルタ（Noneの場合は全て）
    
    Returns
    -------
    Dict[str, Any]
        学習曲線データ
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        exploration_manager = factory_hub.get_exploration_mode_manager()
        if not exploration_manager:
            return {
                "status": "error",
                "message": "ExplorationModeManager not available",
                "error_type": "exploration_mode_manager_not_available"
            }
        
        curve_data = exploration_manager.get_learning_curve(reason_key=reason_key)
        return curve_data
        
    except Exception as e:
        logger.error(f"[Factory] learning curve error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get learning curve: {str(e)}",
            "error_type": "learning_curve_error"
        }


@factory_router.get("/exploration-mode/persona-reason-matrix")
async def factory_exploration_mode_persona_reason_matrix(limit: Optional[int] = 50):
    """
    Factory Layer: 人格×判断理由マトリクスを取得
    
    Parameters
    ----------
    limit : Optional[int]
        集計対象の履歴件数上限（デフォルト: 50）
    
    Returns
    -------
    Dict[str, Any]
        人格×判断理由マトリクス
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        exploration_manager = factory_hub.get_exploration_mode_manager()
        if not exploration_manager:
            return {
                "status": "error",
                "message": "ExplorationModeManager not available",
                "error_type": "exploration_mode_manager_not_available"
            }
        
        matrix_data = exploration_manager.get_persona_reason_matrix(limit=limit)
        return matrix_data
        
    except Exception as e:
        logger.error(f"[Factory] persona-reason matrix error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to get persona-reason matrix: {str(e)}",
            "error_type": "persona_reason_matrix_error"
        }


@factory_router.post("/exploration-mode/check-rollback")
async def factory_exploration_mode_check_rollback():
    """
    Factory Layer: 調整後の悪化を検出してロールバック（Guardrail③）
    
    Returns
    -------
    Dict[str, Any]
        ロールバック結果
    """
    if not factory_hub:
        return {
            "status": "error",
            "message": "Factory Hub not available",
            "error_type": "factory_hub_not_available"
        }
    
    try:
        exploration_manager = factory_hub.get_exploration_mode_manager()
        if not exploration_manager:
            return {
                "status": "error",
                "message": "ExplorationModeManager not available",
                "error_type": "exploration_mode_manager_not_available"
            }
        
        rollback_result = exploration_manager.check_and_rollback()
        return rollback_result
        
    except Exception as e:
        logger.error(f"[Factory] check rollback error: {e}", exc_info=True)
        return {
            "status": "error",
            "message": f"Failed to check rollback: {str(e)}",
            "error_type": "check_rollback_error"
        }

