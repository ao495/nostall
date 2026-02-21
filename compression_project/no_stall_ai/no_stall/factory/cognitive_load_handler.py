"""
cognitive_load_handler.py
疲労設計（Cognitive Load Design）実装

判断回数を設計で削る
- Yes/Noで終わる判断しか要求しない
- 「保留」という正式ルートを用意
- 再開が前提の設計
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from enum import Enum

logger = logging.getLogger("cognitive_load_handler")


class DecisionType(Enum):
    """判断の種類"""
    YES_NO = "yes_no"  # Yes/Noのみ
    SELECT_ONE = "select_one"  # 1つ選択（最大3択）
    DEFER = "defer"  # 保留


class CognitiveLoadHandler:
    """
    疲労設計ハンドラー
    
    判断回数を削減し、再開を前提とした設計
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
        self.decisions_dir = self.base_dir / "logs" / "decisions"
        self.decisions_dir.mkdir(parents=True, exist_ok=True)
        
        # 保留中の判断
        self.pending_decisions: Dict[str, Dict[str, Any]] = {}
    
    def create_decision(
        self,
        decision_id: str,
        question: str,
        decision_type: DecisionType = DecisionType.YES_NO,
        options: Optional[List[str]] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        判断を要求（Yes/Noまたは選択肢）
        
        Parameters
        ----------
        decision_id : str
            判断ID
        question : str
            質問文
        decision_type : DecisionType
            判断の種類
        options : Optional[List[str]]
            選択肢（最大3つ）
        context : Optional[Dict[str, Any]]
            コンテキスト情報
        
        Returns
        -------
        Dict[str, Any]
            判断要求情報
        """
        if decision_type == DecisionType.SELECT_ONE and options:
            if len(options) > 3:
                raise ValueError("選択肢は最大3つまで")
        
        decision = {
            "id": decision_id,
            "question": question,
            "type": decision_type.value,
            "options": options or ["Yes", "No"],
            "context": context or {},
            "status": "pending",
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        
        # 保留リストに追加
        self.pending_decisions[decision_id] = decision
        
        # ファイルに保存
        decision_file = self.decisions_dir / f"{decision_id}.json"
        with open(decision_file, "w", encoding="utf-8") as f:
            json.dump(decision, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[CognitiveLoad] Decision created: {decision_id} ({decision_type.value})")
        
        return {
            "status": "ok",
            "decision_id": decision_id,
            "question": question,
            "type": decision_type.value,
            "options": options or ["Yes", "No"],
            "can_defer": True  # 常に保留可能
        }
    
    def defer_decision(self, decision_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        """
        判断を保留
        
        Parameters
        ----------
        decision_id : str
            判断ID
        reason : Optional[str]
            保留理由
        
        Returns
        -------
        Dict[str, Any]
            保留結果
        """
        if decision_id not in self.pending_decisions:
            return {
                "status": "error",
                "message": f"Decision {decision_id} not found"
            }
        
        decision = self.pending_decisions[decision_id]
        decision["status"] = "deferred"
        decision["deferred_at"] = datetime.now(timezone.utc).isoformat()
        decision["defer_reason"] = reason or "User deferred"
        
        # ファイルを更新
        decision_file = self.decisions_dir / f"{decision_id}.json"
        with open(decision_file, "w", encoding="utf-8") as f:
            json.dump(decision, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[CognitiveLoad] Decision deferred: {decision_id}")
        
        return {
            "status": "ok",
            "decision_id": decision_id,
            "status": "deferred",
            "message": "Decision deferred successfully",
            "can_resume": True
        }
    
    def resolve_decision(
        self,
        decision_id: str,
        answer: str
    ) -> Dict[str, Any]:
        """
        判断を解決
        
        Parameters
        ----------
        decision_id : str
            判断ID
        answer : str
            回答
        
        Returns
        -------
        Dict[str, Any]
            解決結果
        """
        if decision_id not in self.pending_decisions:
            return {
                "status": "error",
                "message": f"Decision {decision_id} not found"
            }
        
        decision = self.pending_decisions[decision_id]
        
        # 選択肢の検証
        if decision["type"] == DecisionType.SELECT_ONE.value:
            if answer not in decision["options"]:
                return {
                    "status": "error",
                    "message": f"Invalid answer. Must be one of: {decision['options']}"
                }
        
        decision["status"] = "resolved"
        decision["answer"] = answer
        decision["resolved_at"] = datetime.now(timezone.utc).isoformat()
        
        # ファイルを更新
        decision_file = self.decisions_dir / f"{decision_id}.json"
        with open(decision_file, "w", encoding="utf-8") as f:
            json.dump(decision, f, indent=2, ensure_ascii=False)
        
        # 保留リストから削除
        del self.pending_decisions[decision_id]
        
        logger.info(f"[CognitiveLoad] Decision resolved: {decision_id} = {answer}")
        
        return {
            "status": "ok",
            "decision_id": decision_id,
            "answer": answer,
            "message": "Decision resolved successfully"
        }
    
    def get_pending_decisions(self) -> List[Dict[str, Any]]:
        """
        保留中の判断を取得
        
        Returns
        -------
        List[Dict[str, Any]]
            保留中の判断リスト
        """
        return list(self.pending_decisions.values())
    
    def can_resume(self, decision_id: str) -> bool:
        """
        判断を再開できるか
        
        Parameters
        ----------
        decision_id : str
            判断ID
        
        Returns
        -------
        bool
            再開可能か
        """
        decision_file = self.decisions_dir / f"{decision_id}.json"
        if not decision_file.exists():
            return False
        
        try:
            with open(decision_file, "r", encoding="utf-8") as f:
                decision = json.load(f)
                return decision.get("status") == "deferred"
        except:
            return False




