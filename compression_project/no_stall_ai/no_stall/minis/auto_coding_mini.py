"""
auto_coding_mini.py
AutoCoding Mini - Hubから呼び出される自動コード生成Mini

コード差分パッチ（UNIFIED DIFF形式）を生成するMini。
"""

import time
import logging
from typing import Dict, Any, Optional
from ..mini_base import MiniBase
from .auto_coding_core import AutoCodingCore

logger = logging.getLogger("auto_coding.mini")


class AutoCodingMini(MiniBase):
    """
    AutoCoding Mini
    
    コード差分パッチを生成するMini。
    """
    
    # デフォルトスキル値
    DEFAULT_SKILLS = {
        "code_patch": 0.40,
        "code_fix": 0.35,
        "code_add": 0.30,
        "code_refactor": 0.25,
    }
    
    def __init__(
        self,
        mini_id: str = None,
        model: str = "gpt-4o-mini",
        heartbeat_interval: int = 5,
        hub_api_url: str = None,
        skills: Optional[Dict[str, float]] = None,
    ):
        """
        AutoCodingMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        model : str
            使用するLLMモデル名
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skills : Dict[str, float], optional
            スキル値の辞書。Noneの場合はデフォルト値を使用
        """
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "monitor", "task", "code_diff"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="code_patch",
        )
        
        self.model = model
        self.coding_core = AutoCodingCore(model=model)
        self.skills = skills or self.DEFAULT_SKILLS.copy()
        
        self.logger.info(f"AutoCodingMini initialized: mini_id={self.mini_id}, model={model}")
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクを実行
        
        Parameters
        ----------
        task : str
            タスク名
        params : Dict[str, Any]
            タスクパラメータ
        
        Returns
        -------
        Dict[str, Any]
            タスク実行結果
        """
        if task == "code_diff":
            return self._execute_code_diff_task(params)
        else:
            # その他のタスクは基底クラスに委譲
            return super().execute_task(task, params)
    
    def _execute_code_diff_task(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Code Diffタスクを実行
        
        Parameters
        ----------
        params : Dict[str, Any]
            タスクパラメータ（operation, instructions, files を含む）
        
        Returns
        -------
        Dict[str, Any]
            Code Diff結果
        """
        operation = params.get("operation", "")
        instructions = params.get("instructions", "")
        files = params.get("files", {})
        
        if not instructions:
            self.logger.warning("Code diff task received but 'instructions' parameter is missing")
            return {
                "status": "error",
                "message": "code_diff_failed",
                "detail": "Missing 'instructions' parameter",
            }
        
        if not files:
            self.logger.warning("Code diff task received but 'files' parameter is missing")
            return {
                "status": "error",
                "message": "code_diff_failed",
                "detail": "Missing 'files' parameter",
            }
        
        # AutoCoding Coreでdiffを生成
        try:
            start_time = time.time()
            diff = self.coding_core.generate_diff(base_files=files, instructions=instructions)
            elapsed = time.time() - start_time
            
            return {
                "status": "ok",
                "diff": diff,
                "latency": elapsed,
                "meta": {
                    "mini_id": self.mini_id,
                    "operation": operation,
                    "model": self.model,
                    "files_count": len(files),
                },
            }
        except Exception as e:
            self.logger.error(f"Code diff task execution failed: {e}")
            return {
                "status": "error",
                "message": "code_diff_failed",
                "detail": str(e),
            }
    
    def get_skills(self) -> Dict[str, float]:
        """
        スキル値を取得
        
        Returns
        -------
        Dict[str, float]
            スキル値の辞書
        """
        return self.skills.copy()
    
    def update_skill(self, operation: str, value: float) -> None:
        """
        スキル値を更新
        
        Parameters
        ----------
        operation : str
            操作名
        value : float
            新しいスキル値（0.0-1.0）
        """
        self.skills[operation] = max(0.0, min(1.0, value))
        self.logger.debug(f"Updated skill for {operation}: {value}")














