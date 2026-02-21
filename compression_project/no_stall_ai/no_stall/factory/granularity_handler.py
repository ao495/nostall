"""
granularity_handler.py
粒度設計（Granularity Design）実装

粒度は「判断が1つで済む大きさ」
= 1チェックポイントにつき Yes / No / 保留 が即出せる

ルール：
- 30〜90分で到達できる
- 成果物が1つだけある
- 失敗しても"位置"が確定する
- CPは5前後が最強
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone, timedelta
from enum import Enum

logger = logging.getLogger("granularity_handler")


class CheckpointStatus(Enum):
    """チェックポイントの状態"""
    PENDING = "pending"  # 未到達
    IN_PROGRESS = "in_progress"  # 進行中
    COMPLETED = "completed"  # 完了
    BLOCKED = "blocked"  # ブロック
    DEFERRED = "deferred"  # 保留


class GranularityHandler:
    """
    粒度設計ハンドラー
    
    粒度 = 「1判断・1成果・1セッション」
    """
    
    def __init__(self, base_dir: Optional[Path] = None, observability_handler: Optional[Any] = None):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            ベースディレクトリ
        observability_handler : Optional[Any]
            観測設計ハンドラー（粒度再調整の記録用）
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]
        
        self.base_dir = Path(base_dir)
        self.granularity_dir = self.base_dir / "logs" / "granularity"
        self.granularity_dir.mkdir(parents=True, exist_ok=True)
        self.observability_handler = observability_handler
        
        # 推奨チェックポイントテンプレート
        self.recommended_checkpoints = [
            {
                "id": "CP0",
                "name": "スタート（設計）",
                "description": "目的、やらないこと、制約を確定",
                "expected_duration_min": 30,
                "deliverable": "設計ドキュメント",
                "decision_question": "進めてよい？"
            },
            {
                "id": "CP1",
                "name": "構造",
                "description": "モジュール分割、データの流れ、境界（入力/出力）",
                "expected_duration_min": 60,
                "deliverable": "構造設計",
                "decision_question": "この形で行く？"
            },
            {
                "id": "CP2",
                "name": "最小動作",
                "description": "1ルート通る、ダミーOK",
                "expected_duration_min": 45,
                "deliverable": "動作確認",
                "decision_question": "壊れず動く？"
            },
            {
                "id": "CP3",
                "name": "失敗系",
                "description": "エラー1つ通す、巻き取り確認",
                "expected_duration_min": 60,
                "deliverable": "エラーハンドリング",
                "decision_question": "止まって次に進める？"
            },
            {
                "id": "CP4",
                "name": "完成",
                "description": "要件満たす、ログ残る",
                "expected_duration_min": 30,
                "deliverable": "完成品",
                "decision_question": "ゴール到達？"
            }
        ]
    
    def create_task_checkpoints(
        self,
        task_id: str,
        custom_checkpoints: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        タスクのチェックポイントを作成
        
        Parameters
        ----------
        task_id : str
            タスクID
        custom_checkpoints : Optional[List[Dict[str, Any]]]
            カスタムチェックポイント（Noneの場合は推奨テンプレートを使用）
        
        Returns
        -------
        Dict[str, Any]
            チェックポイント作成結果
        """
        checkpoints = custom_checkpoints or self.recommended_checkpoints
        
        # 粒度検証
        validation = self._validate_granularity(checkpoints)
        if not validation["valid"]:
            # 粒度再調整を記録（観測設計と連携）
            if self.observability_handler:
                try:
                    self.observability_handler.record_granularity_adjustment(
                        from_granularity="invalid",
                        to_granularity="validated",
                        reason=validation["reason"]
                    )
                except:
                    pass
            
            return {
                "status": "error",
                "message": f"Granularity validation failed: {validation['reason']}",
                "validation": validation
            }
        
        task_checkpoints = {
            "task_id": task_id,
            "checkpoints": [],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "current_cp": None,
            "status": "pending"
        }
        
        for cp_template in checkpoints:
            cp = {
                **cp_template,
                "status": CheckpointStatus.PENDING.value,
                "started_at": None,
                "completed_at": None,
                "blocked_reason": None,
                "position": None,  # 失敗時の位置
                "next_options": []  # 次に試す選択肢
            }
            task_checkpoints["checkpoints"].append(cp)
        
        # ファイルに保存
        task_file = self.granularity_dir / f"{task_id}_checkpoints.json"
        with open(task_file, "w", encoding="utf-8") as f:
            json.dump(task_checkpoints, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[Granularity] Checkpoints created for task {task_id}: {len(checkpoints)} CPs")
        
        return {
            "status": "ok",
            "task_id": task_id,
            "checkpoints": checkpoints,
            "message": f"Created {len(checkpoints)} checkpoints"
        }
    
    def _validate_granularity(self, checkpoints: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        粒度を検証
        
        Parameters
        ----------
        checkpoints : List[Dict[str, Any]]
            チェックポイントリスト
        
        Returns
        -------
        Dict[str, Any]
            検証結果
        """
        # ルール①：30〜90分で到達できる
        for cp in checkpoints:
            duration = cp.get("expected_duration_min", 0)
            if duration < 30:
                return {
                    "valid": False,
                    "reason": f"CP {cp.get('id')} is too fine-grained (duration: {duration}min < 30min)"
                }
            if duration > 90:
                return {
                    "valid": False,
                    "reason": f"CP {cp.get('id')} is too coarse (duration: {duration}min > 90min)"
                }
        
        # ルール②：成果物が1つだけある
        for cp in checkpoints:
            deliverable = cp.get("deliverable")
            if not deliverable or isinstance(deliverable, list):
                return {
                    "valid": False,
                    "reason": f"CP {cp.get('id')} must have exactly one deliverable"
                }
        
        # ルール③：判断質問がある
        for cp in checkpoints:
            if not cp.get("decision_question"):
                return {
                    "valid": False,
                    "reason": f"CP {cp.get('id')} must have a decision question (Yes/No/Defer)"
                }
        
        # CP数は5前後が最強
        cp_count = len(checkpoints)
        if cp_count < 3:
            return {
                "valid": False,
                "reason": f"Too few checkpoints ({cp_count}). Recommended: 5±2"
            }
        if cp_count > 7:
            return {
                "valid": False,
                "reason": f"Too many checkpoints ({cp_count}). Recommended: 5±2"
            }
        
        return {"valid": True, "reason": "All validation passed"}
    
    def start_checkpoint(
        self,
        task_id: str,
        checkpoint_id: str
    ) -> Dict[str, Any]:
        """
        チェックポイントを開始
        
        Parameters
        ----------
        task_id : str
            タスクID
        checkpoint_id : str
            チェックポイントID
        
        Returns
        -------
        Dict[str, Any]
            開始結果
        """
        task_file = self.granularity_dir / f"{task_id}_checkpoints.json"
        if not task_file.exists():
            return {"status": "error", "message": f"Task {task_id} not found"}
        
        with open(task_file, "r", encoding="utf-8") as f:
            task_data = json.load(f)
        
        # チェックポイントを探す
        cp = None
        for checkpoint in task_data["checkpoints"]:
            if checkpoint["id"] == checkpoint_id:
                cp = checkpoint
                break
        
        if not cp:
            return {"status": "error", "message": f"Checkpoint {checkpoint_id} not found"}
        
        cp["status"] = CheckpointStatus.IN_PROGRESS.value
        cp["started_at"] = datetime.now(timezone.utc).isoformat()
        task_data["current_cp"] = checkpoint_id
        
        with open(task_file, "w", encoding="utf-8") as f:
            json.dump(task_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[Granularity] Checkpoint {checkpoint_id} started for task {task_id}")
        
        return {
            "status": "ok",
            "checkpoint_id": checkpoint_id,
            "decision_question": cp.get("decision_question"),
            "message": f"Checkpoint {checkpoint_id} started"
        }
    
    def complete_checkpoint(
        self,
        task_id: str,
        checkpoint_id: str,
        decision: str,  # "yes", "no", "defer"
        deliverable: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        チェックポイントを完了
        
        Parameters
        ----------
        task_id : str
            タスクID
        checkpoint_id : str
            チェックポイントID
        decision : str
            判断（"yes", "no", "defer"）
        deliverable : Optional[str]
            成果物（確認用）
        
        Returns
        -------
        Dict[str, Any]
            完了結果
        """
        task_file = self.granularity_dir / f"{task_id}_checkpoints.json"
        if not task_file.exists():
            return {"status": "error", "message": f"Task {task_id} not found"}
        
        with open(task_file, "r", encoding="utf-8") as f:
            task_data = json.load(f)
        
        # チェックポイントを探す
        cp = None
        for checkpoint in task_data["checkpoints"]:
            if checkpoint["id"] == checkpoint_id:
                cp = checkpoint
                break
        
        if not cp:
            return {"status": "error", "message": f"Checkpoint {checkpoint_id} not found"}
        
        if decision == "yes":
            cp["status"] = CheckpointStatus.COMPLETED.value
            cp["completed_at"] = datetime.now(timezone.utc).isoformat()
            if deliverable:
                cp["deliverable_confirmed"] = deliverable
        elif decision == "no":
            cp["status"] = CheckpointStatus.BLOCKED.value
            cp["blocked_at"] = datetime.now(timezone.utc).isoformat()
            # 観測設計に停滞を記録
            if self.observability_handler:
                try:
                    self.observability_handler.record_checkpoint_stagnation(checkpoint_id)
                except:
                    pass
        elif decision == "defer":
            cp["status"] = CheckpointStatus.DEFERRED.value
            cp["deferred_at"] = datetime.now(timezone.utc).isoformat()
        else:
            return {"status": "error", "message": f"Invalid decision: {decision}. Must be yes/no/defer"}
        
        # 次のチェックポイントを決定
        next_cp = self._get_next_checkpoint(task_data["checkpoints"], checkpoint_id, decision)
        task_data["current_cp"] = next_cp
        
        with open(task_file, "w", encoding="utf-8") as f:
            json.dump(task_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[Granularity] Checkpoint {checkpoint_id} completed with decision: {decision}")
        
        return {
            "status": "ok",
            "checkpoint_id": checkpoint_id,
            "decision": decision,
            "next_checkpoint": next_cp,
            "message": f"Checkpoint {checkpoint_id} completed"
        }
    
    def record_checkpoint_position(
        self,
        task_id: str,
        checkpoint_id: str,
        position: str,
        next_options: List[str]
    ) -> Dict[str, Any]:
        """
        チェックポイントの位置を記録（失敗時）
        
        失敗しても"位置"が確定する
        
        Parameters
        ----------
        task_id : str
            タスクID
        checkpoint_id : str
            チェックポイントID
        position : str
            現在位置（どこで詰まったか）
        next_options : List[str]
            次に試す選択肢（2〜3個）
        
        Returns
        -------
        Dict[str, Any]
            記録結果
        """
        task_file = self.granularity_dir / f"{task_id}_checkpoints.json"
        if not task_file.exists():
            return {"status": "error", "message": f"Task {task_id} not found"}
        
        with open(task_file, "r", encoding="utf-8") as f:
            task_data = json.load(f)
        
        # チェックポイントを探す
        cp = None
        for checkpoint in task_data["checkpoints"]:
            if checkpoint["id"] == checkpoint_id:
                cp = checkpoint
                break
        
        if not cp:
            return {"status": "error", "message": f"Checkpoint {checkpoint_id} not found"}
        
        cp["position"] = position
        cp["next_options"] = next_options[:3]  # 最大3つ
        
        with open(task_file, "w", encoding="utf-8") as f:
            json.dump(task_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[Granularity] Position recorded for CP {checkpoint_id}: {position}")
        
        return {
            "status": "ok",
            "checkpoint_id": checkpoint_id,
            "position": position,
            "next_options": next_options,
            "message": "Position recorded"
        }
    
    def _get_next_checkpoint(
        self,
        checkpoints: List[Dict[str, Any]],
        current_id: str,
        decision: str
    ) -> Optional[str]:
        """次のチェックポイントを決定"""
        if decision == "defer":
            return current_id  # 保留の場合は同じCP
        
        current_index = None
        for i, cp in enumerate(checkpoints):
            if cp["id"] == current_id:
                current_index = i
                break
        
        if current_index is None:
            return None
        
        if decision == "yes":
            # 次のCPへ
            if current_index + 1 < len(checkpoints):
                return checkpoints[current_index + 1]["id"]
            return None  # すべて完了
        else:  # no
            # ブロックされた場合は同じCPに留まる
            return current_id
    
    def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """
        タスクの状態を取得
        
        Returns
        -------
        Dict[str, Any]
            タスク状態
        """
        task_file = self.granularity_dir / f"{task_id}_checkpoints.json"
        if not task_file.exists():
            return {"status": "error", "message": f"Task {task_id} not found"}
        
        with open(task_file, "r", encoding="utf-8") as f:
            task_data = json.load(f)
        
        # 統計
        total = len(task_data["checkpoints"])
        completed = sum(1 for cp in task_data["checkpoints"] if cp["status"] == CheckpointStatus.COMPLETED.value)
        in_progress = sum(1 for cp in task_data["checkpoints"] if cp["status"] == CheckpointStatus.IN_PROGRESS.value)
        blocked = sum(1 for cp in task_data["checkpoints"] if cp["status"] == CheckpointStatus.BLOCKED.value)
        
        return {
            "status": "ok",
            "task_id": task_id,
            "current_cp": task_data.get("current_cp"),
            "statistics": {
                "total": total,
                "completed": completed,
                "in_progress": in_progress,
                "blocked": blocked,
                "pending": total - completed - in_progress - blocked
            },
            "checkpoints": task_data["checkpoints"]
        }

