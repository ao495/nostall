"""
exit_handler.py
終了設計（Exit Design）実装

終了の種類を分ける
- 正常終了（ゴール達成）
- 健全終了（今回は無理と判断）
- 一時終了（保留）
全部"成功扱い"
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timezone
from enum import Enum

logger = logging.getLogger("exit_handler")


class ExitType(Enum):
    """終了の種類"""
    SUCCESS = "success"  # 正常終了（ゴール達成）
    HEALTHY = "healthy"  # 健全終了（今回は無理と判断）
    TEMPORARY = "temporary"  # 一時終了（保留）


class ExitHandler:
    """
    終了設計ハンドラー
    
    「やめる」が失敗にならない設計
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            ベースディレクトリ
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]
        
        self.base_dir = Path(base_dir)
        self.exits_dir = self.base_dir / "logs" / "exits"
        self.exits_dir.mkdir(parents=True, exist_ok=True)
    
    def exit(
        self,
        exit_type: ExitType,
        task_id: str,
        reason: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        終了を記録
        
        Parameters
        ----------
        exit_type : ExitType
            終了の種類
        task_id : str
            タスクID
        reason : Optional[str]
            終了理由
        context : Optional[Dict[str, Any]]
            コンテキスト情報
        
        Returns
        -------
        Dict[str, Any]
            終了記録
        """
        timestamp = datetime.now(timezone.utc)
        exit_id = f"{task_id}_{exit_type.value}_{timestamp.strftime('%Y%m%d_%H%M%S')}"
        
        exit_record = {
            "id": exit_id,
            "task_id": task_id,
            "exit_type": exit_type.value,
            "timestamp": timestamp.isoformat(),
            "reason": reason or f"Exited with {exit_type.value}",
            "context": context or {},
            "status": "success"  # すべて成功扱い
        }
        
        # ファイルに保存
        exit_file = self.exits_dir / f"{exit_id}.json"
        with open(exit_file, "w", encoding="utf-8") as f:
            json.dump(exit_record, f, indent=2, ensure_ascii=False)
        
        # ログ出力
        logger.info(
            f"[Exit] {exit_type.value}: task={task_id}, reason={reason}"
        )
        
        return {
            "status": "ok",
            "exit_id": exit_id,
            "exit_type": exit_type.value,
            "message": f"Exited successfully with {exit_type.value}",
            "is_success": True  # すべて成功扱い
        }
    
    def exit_success(self, task_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """正常終了（ゴール達成）"""
        return self.exit(ExitType.SUCCESS, task_id, reason or "Goal achieved")
    
    def exit_healthy(self, task_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """健全終了（今回は無理と判断）"""
        return self.exit(ExitType.HEALTHY, task_id, reason or "Not feasible this time")
    
    def exit_temporary(self, task_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """一時終了（保留）"""
        return self.exit(ExitType.TEMPORARY, task_id, reason or "Deferred for later")




