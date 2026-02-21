"""
responsibility_handler.py
責任分離設計（Responsibility Design）実装

明確に分ける
- モデル：考える・提案する
- NoStall：止める・進める・配置を変える
- 人間：最終決定（必要な時だけ）

誰も"全部の責任"を持たない設計
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from enum import Enum

logger = logging.getLogger("responsibility_handler")


class Responsibility(Enum):
    """責任の種類"""
    MODEL = "model"  # 考える・提案する
    NOSTALL = "nostall"  # 止める・進める・配置を変える
    HUMAN = "human"  # 最終決定（必要な時だけ）


class ResponsibilityHandler:
    """
    責任分離設計ハンドラー
    
    誰も"全部の責任"を持たない設計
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
        self.responsibility_dir = self.base_dir / "logs" / "responsibility"
        self.responsibility_dir.mkdir(parents=True, exist_ok=True)
    
    def assign_responsibility(
        self,
        task_id: str,
        responsibility: Responsibility,
        action: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        責任を割り当て
        
        Parameters
        ----------
        task_id : str
            タスクID
        responsibility : Responsibility
            責任の種類
        action : str
            アクション
        context : Optional[Dict[str, Any]]
            コンテキスト情報
        
        Returns
        -------
        Dict[str, Any]
            責任割り当て記録
        """
        record = {
            "task_id": task_id,
            "responsibility": responsibility.value,
            "action": action,
            "context": context or {},
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # ファイルに保存
        record_file = self.responsibility_dir / f"{task_id}_{responsibility.value}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(record_file, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[Responsibility] {responsibility.value} assigned: {action} (task: {task_id})")
        
        return {
            "status": "ok",
            "task_id": task_id,
            "responsibility": responsibility.value,
            "action": action,
            "message": f"Responsibility assigned to {responsibility.value}"
        }
    
    def model_thinks(
        self,
        task_id: str,
        question: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        モデルに考える・提案させる
        
        Parameters
        ----------
        task_id : str
            タスクID
        question : str
            質問・課題
        context : Optional[Dict[str, Any]]
            コンテキスト情報
        
        Returns
        -------
        Dict[str, Any]
            モデルの責任範囲
        """
        return self.assign_responsibility(
            task_id,
            Responsibility.MODEL,
            "think_and_propose",
            {
                "question": question,
                **(context or {})
            }
        )
    
    def nostall_controls(
        self,
        task_id: str,
        control_action: str,  # "stop", "proceed", "reposition"
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        NoStallに止める・進める・配置を変えさせる
        
        Parameters
        ----------
        task_id : str
            タスクID
        control_action : str
            制御アクション（"stop", "proceed", "reposition"）
        context : Optional[Dict[str, Any]]
            コンテキスト情報
        
        Returns
        -------
        Dict[str, Any]
            NoStallの責任範囲
        """
        if control_action not in ["stop", "proceed", "reposition"]:
            return {
                "status": "error",
                "message": f"Invalid control action: {control_action}. Must be one of: stop, proceed, reposition"
            }
        
        return self.assign_responsibility(
            task_id,
            Responsibility.NOSTALL,
            control_action,
            context
        )
    
    def human_decides(
        self,
        task_id: str,
        decision: str,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        人間に最終決定させる（必要な時だけ）
        
        Parameters
        ----------
        task_id : str
            タスクID
        decision : str
            決定内容
        context : Optional[Dict[str, Any]]
            コンテキスト情報
        
        Returns
        -------
        Dict[str, Any]
            人間の責任範囲
        """
        return self.assign_responsibility(
            task_id,
            Responsibility.HUMAN,
            "final_decision",
            {
                "decision": decision,
                **(context or {})
            }
        )
    
    def get_responsibility_summary(self, task_id: str) -> Dict[str, Any]:
        """
        タスクの責任分離サマリーを取得
        
        Parameters
        ----------
        task_id : str
            タスクID
        
        Returns
        -------
        Dict[str, Any]
            責任分離サマリー
        """
        # タスクに関連する責任記録を取得
        records = []
        for record_file in self.responsibility_dir.glob(f"{task_id}_*.json"):
            try:
                with open(record_file, "r", encoding="utf-8") as f:
                    records.append(json.load(f))
            except Exception as e:
                logger.warning(f"[ResponsibilityHandler] Failed to load {record_file}: {e}")
        
        # 責任別に集計
        by_responsibility = {
            "model": [],
            "nostall": [],
            "human": []
        }
        
        for record in records:
            resp = record.get("responsibility")
            if resp in by_responsibility:
                by_responsibility[resp].append(record)
        
        return {
            "task_id": task_id,
            "by_responsibility": by_responsibility,
            "total_actions": len(records),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }



