"""
deepseek_worker_mini.py
DeepSeek Worker Mini - Hubから呼び出されるWorker MiniのAPIラッパー

DeepSeekローカル実行をMiniとして統合する。
"""

import time
import logging
from typing import Dict, Any, Optional
from ..mini_base import MiniBase
from .deepseek_worker_core import DeepSeekWorkerCore

logger = logging.getLogger("deepseek_worker.mini")


class DeepSeekWorkerMini(MiniBase):
    """
    DeepSeek Worker Mini
    
    DeepSeekローカル実行をMiniとして統合する。
    """
    
    # デフォルトスキル値
    DEFAULT_SKILLS = {
        "summarize": 0.35,
        "rewrite": 0.30,
        "generate": 0.25,
        "fix": 0.20,
        "markdown": 0.25,
        "json": 0.20,
        "code_fix": 0.15,
    }
    
    def __init__(
        self,
        mini_id: str = None,
        model_path: str = "models/deepseek",
        heartbeat_interval: int = 5,
        hub_api_url: str = None,
        skills: Optional[Dict[str, float]] = None,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        timeout: int = 60,
    ):
        """
        DeepSeekWorkerMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        model_path : str
            DeepSeekモデルのパスまたはエンドポイント（後方互換性のため保持）
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skills : Dict[str, float], optional
            スキル値の辞書。Noneの場合はデフォルト値を使用
        base_url : str, optional
            ローカルDeepSeek APIのベースURL
        model_name : str, optional
            使用するモデル名
        max_tokens : int, optional
            最大トークン数（DeepSeekWorkerCoreに渡される）
        temperature : float, optional
            温度パラメータ（DeepSeekWorkerCoreに渡される）
        timeout : int
            HTTPリクエストのタイムアウト（秒）（DeepSeekWorkerCoreに渡される）
        """
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "monitor", "task", "commit"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="general",
        )
        
        self.model_path = model_path
        self.worker_core = DeepSeekWorkerCore(
            model_path=model_path,
            base_url=base_url,
            model_name=model_name,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
        )
        self.skills = skills or self.DEFAULT_SKILLS.copy()
        
        self.logger.info(
            f"DeepSeekWorkerMini initialized: mini_id={self.mini_id}, "
            f"base_url={base_url or 'default'}, model_name={model_name or 'default'}, "
            f"max_tokens={max_tokens}, temperature={temperature}, timeout={timeout}"
        )
    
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
        if task == "commit":
            return self._execute_commit_task(params)
        else:
            # その他のタスクは基底クラスに委譲
            return super().execute_task(task, params)
    
    def _execute_commit_task(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commitタスクを実行
        
        Parameters
        ----------
        params : Dict[str, Any]
            タスクパラメータ（operation, content を含む）
        
        Returns
        -------
        Dict[str, Any]
            Commit結果
        """
        operation = params.get("operation", "")
        content = params.get("content", "")
        
        if not operation:
            self.logger.warning("Commit task received but 'operation' parameter is missing")
            return {
                "status": "error",
                "message": "commit_failed",
                "detail": "Missing 'operation' parameter",
            }
        
        if not content:
            self.logger.warning("Commit task received but 'content' parameter is missing")
            return {
                "status": "error",
                "message": "commit_failed",
                "detail": "Missing 'content' parameter",
            }
        
        # DeepSeek Worker Coreで実行
        try:
            start_time = time.time()
            result = self.worker_core.run(content, operation)
            elapsed = time.time() - start_time
            
            if result.get("status") == "ok":
                return {
                    "status": "ok",
                    "result": result.get("result", ""),
                    "latency": result.get("latency", elapsed),
                    "meta": {
                        "mini_id": self.mini_id,
                        "operation": operation,
                        "model_path": self.model_path,
                    },
                }
            else:
                return {
                    "status": "error",
                    "message": result.get("error", "commit_failed"),
                    "latency": result.get("latency", elapsed),
                }
        except Exception as e:
            self.logger.error(f"Commit task execution failed: {e}")
            return {
                "status": "error",
                "message": "commit_failed",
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

