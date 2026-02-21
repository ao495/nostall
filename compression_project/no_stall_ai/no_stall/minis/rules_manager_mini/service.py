"""
rules_manager_mini/service.py
Rules Manager Mini Service - FastAPI アプリケーション

Uvicorn で起動可能な FastAPI アプリとして実装。
既存の RulesManagerMini クラスを利用してルール管理機能を提供します。
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging

# RulesManagerMini のインポート
try:
    from no_stall_ai.no_stall.minis.rules_manager_mini.rules_manager_core import RulesManagerMini
except ImportError:
    try:
        from no_stall.minis.rules_manager_mini.rules_manager_core import RulesManagerMini
    except ImportError:
        # 相対インポートを試す
        from .rules_manager_core import RulesManagerMini

logger = logging.getLogger("rules_manager_mini.service")

# FastAPI アプリケーションの作成
app = FastAPI(title="RulesmanagerMini Service")

# RulesManagerMini インスタンス（グローバル）
_mini_instance: Optional[RulesManagerMini] = None


def get_mini_instance() -> RulesManagerMini:
    """RulesManagerMini インスタンスを取得（シングルトン）"""
    global _mini_instance
    if _mini_instance is None:
        _mini_instance = RulesManagerMini(
            mini_id="rules_manager_mini_001",
            task_port=9004,  # commander_config.json の port に合わせる
        )
        logger.info(f"RulesManagerMini instance created: {_mini_instance.mini_id}")
    return _mini_instance


# FastAPI の startup イベントで Hub 登録と heartbeat を開始
@app.on_event("startup")
async def startup_event():
    """uvicorn 起動時に Hub 登録と heartbeat を開始"""
    try:
        mini = get_mini_instance()
        mini.register_to_hub()
        mini.start_heartbeat()
        logger.info("RulesManagerMini registered to Hub and heartbeat started")
    except Exception as e:
        logger.warning(f"Failed to register to Hub on startup: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    """uvicorn 終了時の処理"""
    if _mini_instance:
        _mini_instance.stop_heartbeat()
        logger.info("RulesManagerMini heartbeat stopped")


@app.get("/")
async def root():
    """ルートエンドポイント"""
    return {
        "status": "ok",
        "service": "RulesmanagerMini",
        "mini_id": get_mini_instance().mini_id if _mini_instance else "not_initialized"
    }


@app.get("/health")
async def health():
    """ヘルスチェックエンドポイント"""
    return {"status": "ok", "service": "RulesmanagerMini"}


class TaskRequest(BaseModel):
    """タスクリクエストモデル"""
    task: str
    params: Dict[str, Any] = {}


@app.post("/run")
async def run(request: TaskRequest):
    """
    タスク実行エンドポイント
    
    Parameters
    ----------
    request : TaskRequest
        タスクリクエスト（task と params を含む）
    
    Returns
    -------
    Dict[str, Any]
        タスク実行結果
    """
    try:
        mini = get_mini_instance()
        result = mini.execute_task(request.task, request.params)
        return {
            "status": "ok",
            "result": result
        }
    except Exception as e:
        logger.exception(f"Error executing task: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/task")
async def task(payload: Dict[str, Any]):
    """
    Zero-Token Protocol 対応のタスクエンドポイント
    
    Parameters
    ----------
    payload : Dict[str, Any]
        タスクペイロード
    
    Returns
    -------
    Dict[str, Any]
        タスク実行結果
    """
    try:
        mini = get_mini_instance()
        
        # Zero-Token Protocol の形式に合わせて処理
        task_name = payload.get("task", payload.get("op", "unknown"))
        params = payload.get("params", payload.get("args", {}))
        
        result = mini.execute_task(task_name, params)
        
        return {
            "status": "ok",
            "result": result,
            "next": None,
            "confidence": 1.0
        }
    except Exception as e:
        logger.exception(f"Error executing task: {e}")
        raise HTTPException(status_code=500, detail=str(e))




