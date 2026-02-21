"""
NoStall GUI State - 読み取り専用状態取得モジュール

NoStall OSの状態を取得するだけ（書き込みなし）
"""
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timezone
import json
import logging

logger = logging.getLogger("nostall_gui_state")


def get_nostall_status(base_dir: Optional[Path] = None) -> Dict[str, Any]:
    """
    NoStall OSの現在状態を取得（読み取り専用）
    
    Parameters:
        base_dir: NoStall OSのベースディレクトリ（デフォルト: "."）
    
    Returns:
        Dict[str, Any]: 状態情報
    """
    if base_dir is None:
        base_dir = Path(".")
    
    # フェイク実装（ダミー）: まずUIを完成させる
    # TODO: 後で実際のNoStall OSと統合
    status = {
        "status": "OK",
        "last_activity": "2h ago",
        "last_activity_time": datetime.now(timezone.utc).isoformat(),
        "factory_layer": {
            "watchdog": "Monitoring",
            "loop_heal": "Idle",
            "scheduler": "Active"
        },
        "recent_activities": [
            {"time": "2h ago", "message": "Task completed"},
            {"time": "5h ago", "message": "Auto-heal triggered"},
            {"time": "1d ago", "message": "System started"}
        ]
    }
    
    # 将来的に実際の状態を取得するコード（コメントアウト）
    # try:
    #     # ログファイルから最新の活動を取得
    #     logs_dir = base_dir / "logs"
    #     recent_activities = _get_recent_activities(logs_dir)
    #     if recent_activities:
    #         status["recent_activities"] = recent_activities[:5]
    #         if recent_activities:
    #             latest = recent_activities[0]
    #             status["last_activity"] = latest.get("time", "Unknown")
    #             status["last_activity_time"] = latest.get("timestamp")
    #     factory_status = _get_factory_layer_status(base_dir)
    #     if factory_status:
    #         status["factory_layer"].update(factory_status)
    #     status["status"] = _determine_overall_status(status)
    # except Exception as e:
    #     logger.error(f"Failed to get NoStall status: {e}")
    #     status["status"] = "ERROR"
    
    return status


def _get_recent_activities(logs_dir: Path) -> list:
    """
    ログディレクトリから最新の活動を取得
    """
    activities = []
    
    if not logs_dir.exists():
        return activities
    
    try:
        # 複数のログファイルを確認
        log_patterns = [
            "logs/commander.log",
            "logs/factory_tests/*.json",
            "logs/factory_batch/*.jsonl"
        ]
        
        # 最新のログエントリを取得（簡易版）
        # TODO: 実際のログファイル構造に合わせて実装
        
    except Exception as e:
        logger.debug(f"Failed to get recent activities: {e}")
    
    return activities


def _get_factory_layer_status(base_dir: Path) -> Optional[Dict[str, Any]]:
    """
    Factory Layerの状態を取得
    """
    status = {}
    
    try:
        # TODO: FactoryHub API経由で状態を取得
        # または設定ファイルから状態を読み取る
        
        # 仮実装
        status = {
            "watchdog": "Monitoring",
            "loop_heal": "Idle",
            "scheduler": "Active"
        }
        
    except Exception as e:
        logger.debug(f"Failed to get factory layer status: {e}")
    
    return status if status else None


def _determine_overall_status(status: Dict[str, Any]) -> str:
    """
    全体の状態を判定
    """
    factory_status = status.get("factory_layer", {})
    
    # エラー状態のチェック
    for key, value in factory_status.items():
        if isinstance(value, str) and "error" in value.lower():
            return "ERROR"
    
    # OK状態（デフォルト）
    return "OK"

