"""
judge_mini.py
Judge Mini - AI Judge層のMiniラッパー

HubからMiniとして呼び出されるためのラッパー。
"""

from typing import Dict, Any
from ..mini_base import MiniBase
from .judge_mini_core import JudgeMiniCore


class JudgeMini(MiniBase):
    """
    Judge Mini
    
    複数のMiniの出力を評価し、スコアを返すMini。
    """
    
    def __init__(
        self,
        mini_id: str = None,
        heartbeat_interval: int = 5,
        hub_api_url: str = None,
        model: str = "gpt-4o-mini",
    ):
        """
        JudgeMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        model : str
            使用するLLMモデル名（デフォルト: "gpt-4o-mini"）
        """
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "monitor", "task", "judge"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="judge",
        )
        self.judge_core = JudgeMiniCore(model=model)
        self.logger.info(f"JudgeMini initialized: model={model}")
    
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
        if task == "judge":
            return self._execute_judge_task(params)
        else:
            # その他のタスクは基底クラスに委譲
            return super().execute_task(task, params)
    
    def _execute_judge_task(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Judgeタスクを実行
        
        Parameters
        ----------
        params : Dict[str, Any]
            タスクパラメータ（text, operation, candidates を含む）
        
        Returns
        -------
        Dict[str, Any]
            Judge結果
        """
        text = params.get("text", "")
        operation = params.get("operation", "")
        candidates = params.get("candidates", [])
        
        if not text:
            self.logger.warning("Judge task received but 'text' parameter is missing")
            return {
                "status": "error",
                "message": "judge_failed",
                "detail": "Missing 'text' parameter",
            }
        
        if not operation:
            self.logger.warning("Judge task received but 'operation' parameter is missing")
            return {
                "status": "error",
                "message": "judge_failed",
                "detail": "Missing 'operation' parameter",
            }
        
        if not candidates:
            self.logger.warning("Judge task received but 'candidates' parameter is missing")
            return {
                "status": "error",
                "message": "judge_failed",
                "detail": "Missing 'candidates' parameter",
            }
        
        # Judge Coreで評価
        try:
            judge_result = self.judge_core.judge(text, operation, candidates)
            
            if judge_result.get("status") == "ok":
                return {
                    "status": "ok",
                    "result": {
                        "scores": judge_result.get("scores", {}),
                    },
                }
            else:
                return {
                    "status": "error",
                    "message": judge_result.get("message", "judge_failed"),
                }
        except Exception as e:
            self.logger.error(f"Judge task execution failed: {e}")
            return {
                "status": "error",
                "message": "judge_failed",
                "detail": str(e),
            }

