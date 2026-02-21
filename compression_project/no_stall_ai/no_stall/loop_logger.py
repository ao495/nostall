"""
loop_logger.py
Zero-Token Loop Logger - ループ実行ログの記録と管理

AIループの実行履歴を記録し、将来の分析と可視化の基盤を提供
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger("loop_logger")


class LoopLogger:
    """
    Zero-Token Loop の実行ログを記録するクラス
    """
    
    def __init__(self, log_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        log_dir : Optional[Path]
            ログファイルを保存するディレクトリ
            デフォルト: プロジェクトルート / loop_logs
        """
        if log_dir is None:
            # プロジェクトルートを取得
            base = Path(__file__).resolve().parent.parent
            log_dir = base / "loop_logs"
        
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        # ログファイルパス（日付ごと）
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        self.log_file = self.log_dir / f"loop_log_{today}.jsonl"
    
    def log_loop(
        self,
        loop_id: str,
        initial_request: Dict[str, Any],
        history: List[Dict[str, Any]],
        final_status: str,
        duration_ms: float,
        metadata: Optional[Dict[str, Any]] = None,
        step_durations: Optional[List[float]] = None,
        pattern_usage: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        """
        ループ実行ログを記録
        
        Parameters
        ----------
        loop_id : str
            ループID（一意の識別子）
        initial_request : Dict[str, Any]
            初期リクエスト
        history : List[Dict[str, Any]]
            ループ履歴（各ステップのレスポンス）
        final_status : str
            最終ステータス（"done", "abort", "max_iterations", "fallback"）
        duration_ms : float
            実行時間（ミリ秒）
        metadata : Optional[Dict[str, Any]]
            追加メタデータ
        step_durations : Optional[List[float]]
            各ステップの実行時間（ミリ秒）
        pattern_usage : Optional[List[Dict[str, Any]]]
            各ステップで Good Pattern が使われたかどうかの情報
        """
        started_at = datetime.now(timezone.utc)
        
        # ステップ情報を抽出
        steps = []
        step_names = []
        for i, step in enumerate(history):
            mini_name = self._extract_mini_name(step)
            step_info = {
                "index": i,
                "mini": mini_name,
                "result": step.get("result", "unknown"),
                "next": step.get("next", "unknown"),
                "confidence": step.get("confidence", 0.0),
            }
            
            # ステップごとの実行時間を記録
            if step_durations and i < len(step_durations):
                step_info["duration_ms"] = step_durations[i]
            
            # Good Pattern の使用情報を記録
            if pattern_usage and i < len(pattern_usage):
                pattern_info = pattern_usage[i]
                step_info["pattern_applied"] = pattern_info.get("pattern_applied", False)
                if pattern_info.get("pattern_applied"):
                    step_info["pattern_hash"] = pattern_info.get("pattern_hash")
                    step_info["pattern_success_rate"] = pattern_info.get("pattern_success_rate", 0.0)
            
            # Self-Check 情報を追加（data内から抽出）
            if "data" in step and step["data"]:
                self_check = step["data"].get("self_check")
                if self_check:
                    step_info["self_check"] = self_check
                
                step_info["has_data"] = True
                # データのキーを記録（サイズ制限のため）
                step_info["data_keys"] = list(step["data"].keys())
                
                # 特定のデータタイプを記録
                if "generated" in step["data"]:
                    step_info["data_type"] = "generated"
                elif "clarified" in step["data"]:
                    step_info["data_type"] = "clarified"
                elif "checks" in step["data"]:
                    step_info["data_type"] = "checks"
                elif "fixed" in step["data"]:
                    step_info["data_type"] = "fixed"
            
            # Routing 情報を追加（pattern_usageから抽出）
            if pattern_usage and i < len(pattern_usage):
                routing = pattern_usage[i].get("routing")
                if routing:
                    step_info["routing"] = routing
            
            # エラー情報があれば記録
            if "error" in step and step["error"]:
                step_info["error"] = {
                    "code": step["error"].get("code", "unknown"),
                    "message": step["error"].get("message", "")[:200],  # 長すぎる場合は切り詰め
                }
            
            steps.append(step_info)
            step_names.append(mini_name)
        
        # タスクタイプとターゲットを抽出
        task_type = initial_request.get("intent", "unknown")
        target = ""
        if initial_request.get("args"):
            target = initial_request["args"].get("name", initial_request["args"].get("target", ""))
        
        # リトライ回数を計算（同じMiniが連続で呼ばれた回数）
        retries = 0
        if len(step_names) > 1:
            for i in range(1, len(step_names)):
                if step_names[i] == step_names[i-1]:
                    retries += 1
        
        # Plan情報を取得（metadataから）
        plan_data = None
        if metadata:
            plan_data = metadata.get("plan")
        
        # ログエントリを構築
        log_entry = {
            "loop_id": loop_id,
            "started_at": started_at.isoformat(),
            "finished_at": datetime.now(timezone.utc).isoformat(),
            "task_type": task_type,
            "target": target,
            "status": final_status,
            "step_count": len(steps),
            "steps": steps,
            "step_sequence": step_names,  # ステップのシーケンス（分析用）
            "retries": retries,
            "duration_ms": duration_ms,
            "iterations": len(history),
            "initial_request": {
                "op": initial_request.get("op", "unknown"),
                "intent": initial_request.get("intent", "unknown"),
                "args_keys": list(initial_request.get("args", {}).keys()) if initial_request.get("args") else [],
            },
            "metadata": metadata or {},
            "plan": plan_data,  # Plan情報を追加
        }
        
        # JSONL形式で追記
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
            
            logger.info(f"[LoopLogger] Logged loop {loop_id} ({len(steps)} steps, {duration_ms:.2f}ms)")
        except Exception as e:
            logger.error(f"[LoopLogger] Failed to log loop {loop_id}: {e}")
    
    def _extract_mini_name(self, step: Dict[str, Any]) -> str:
        """
        ステップから Mini 名を抽出
        
        Parameters
        ----------
        step : Dict[str, Any]
            ステップ情報
        
        Returns
        -------
        str
            Mini 名（推測）
        """
        # data から推測
        data = step.get("data", {})
        if "clarified" in data:
            return "clarify"
        elif "generated" in data:
            return "generate"
        elif "fixed" in data:
            return "fix"
        elif "checks" in data:
            return "check"
        
        # next から推測
        next_op = step.get("next", "")
        if next_op:
            return next_op
        
        return "unknown"
    
    def get_recent_loops(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        最近のループログを取得
        
        Parameters
        ----------
        limit : int
            取得件数
        
        Returns
        -------
        List[Dict[str, Any]]
            ループログのリスト
        """
        if not self.log_file.exists():
            return []
        
        loops = []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
                # 最後の limit 行を取得
                for line in lines[-limit:]:
                    if line.strip():
                        loops.append(json.loads(line))
        except Exception as e:
            logger.error(f"[LoopLogger] Failed to read loops: {e}")
        
        return loops
    
    def get_loop_stats(self) -> Dict[str, Any]:
        """
        ループ統計を取得
        
        Returns
        -------
        Dict[str, Any]
            統計情報
        """
        if not self.log_file.exists():
            return {
                "total_loops": 0,
                "success_rate": 0.0,
                "avg_duration_ms": 0.0,
                "avg_iterations": 0.0,
            }
        
        loops = []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        loops.append(json.loads(line))
        except Exception as e:
            logger.error(f"[LoopLogger] Failed to read loops for stats: {e}")
            return {}
        
        if not loops:
            return {
                "total_loops": 0,
                "success_rate": 0.0,
                "avg_duration_ms": 0.0,
                "avg_iterations": 0.0,
            }
        
        total = len(loops)
        successful = sum(1 for loop in loops if loop.get("final_status") == "done")
        avg_duration = sum(loop.get("duration_ms", 0) for loop in loops) / total
        avg_iterations = sum(loop.get("iterations", 0) for loop in loops) / total
        
        # タスクタイプ別の統計
        by_task_type = {}
        for loop in loops:
            task_type = loop.get("task_type", "unknown")
            if task_type not in by_task_type:
                by_task_type[task_type] = {"count": 0, "successful": 0}
            by_task_type[task_type]["count"] += 1
            if loop.get("status") == "done":
                by_task_type[task_type]["successful"] += 1
        
        for task_type in by_task_type:
            task_stats = by_task_type[task_type]
            task_stats["success_rate"] = task_stats["successful"] / task_stats["count"] if task_stats["count"] > 0 else 0.0
        
        return {
            "total_loops": total,
            "successful_loops": successful,
            "success_rate": successful / total if total > 0 else 0.0,
            "avg_duration_ms": avg_duration,
            "avg_iterations": avg_iterations,
            "by_task_type": by_task_type,
            "log_file": str(self.log_file),
        }

