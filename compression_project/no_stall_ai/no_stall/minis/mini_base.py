"""
mini_base.py (minis配下)
NoStall Mini Base Class - すべてのMiniノードの基底クラス

このファイルは、no_stall.mini_base から MiniBase を再エクスポートします。
これにより、no_stall.minis.mini_base から MiniBase をインポートできるようになります。
"""

# no_stall.mini_base から MiniBase をインポート
try:
    from ...mini_base import MiniBase
except ImportError:
    try:
        from no_stall.mini_base import MiniBase
    except ImportError:
        try:
            from no_stall_ai.no_stall.mini_base import MiniBase
        except ImportError:
            # フォールバック: 簡易実装（緊急時のみ）
            import abc
            import requests
            import time
            import uuid
            import logging
            from typing import Optional, List, Dict, Any
            from fastapi import FastAPI
            
            class MiniBase(abc.ABC):
                """
                Mini の基底クラス（フォールバック版）
                全ての Mini はこれを継承する
                """
                
                def __init__(self, mini_id: Optional[str] = None, role: Optional[str] = None, hub_url: Optional[str] = None, 
                           capabilities: Optional[List[str]] = None, heartbeat_interval: int = 5, 
                           hub_api_url: Optional[str] = None, skill: Optional[str] = None, task_port: Optional[int] = None):
                    self.mini_id = mini_id or f"mini_{str(uuid.uuid4())[:8]}"
                    self.role = role or "general"
                    self.hub_url = (hub_url or hub_api_url or "http://127.0.0.1:8100").rstrip("/")
                    self.capabilities = capabilities or ["heartbeat", "monitor", "task"]
                    self.heartbeat_interval = heartbeat_interval
                    self.skill = skill or "general"
                    self.task_port = task_port
                    self.task_app = FastAPI(title=f"Mini Task API - {self.mini_id}")
                    self.logger = logging.getLogger(self.mini_id)
                    self.state = "idle"
                
                def heartbeat(self):
                    """HubにMiniが稼働中であることを通知"""
                    try:
                        res = requests.post(
                            f"{self.hub_url}/api/minis/heartbeat",
                            json={"mini_id": self.mini_id},
                            timeout=5
                        )
                        return res.status_code == 200
                    except Exception:
                        return False
                
                def register(self, router_rules=None):
                    """Mini を Hub に登録"""
                    if router_rules is None:
                        router_rules = []
                    
                    payload = {
                        "mini_id": self.mini_id,
                        "role": self.role,
                        "router_rules": router_rules
                    }
                    
                    try:
                        res = requests.post(
                            f"{self.hub_url}/api/minis/register",
                            json=payload,
                            timeout=5
                        )
                        res.raise_for_status()
                        return res.json()
                    except Exception as e:
                        self.logger.error(f"[MiniBase] Registration failed: {e}")
                        return None
                
                def register_to_hub(self) -> bool:
                    """HubにMiniを登録"""
                    return self.register() is not None
                
                def send_heartbeat(self, status: str = "active") -> bool:
                    """Hubに心拍を送信"""
                    return self.heartbeat()
                
                def start_heartbeat(self):
                    """心拍送信を開始（簡易実装）"""
                    pass
                
                def stop_heartbeat(self):
                    """心拍送信を停止（簡易実装）"""
                    pass
                
                @abc.abstractmethod
                def run_task(self, task: dict):
                    """Mini固有の処理"""
                    pass
                
                def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
                    """タスクを実行（派生クラスでオーバーライド）"""
                    return {
                        "status": "ok",
                        "result": f"Task '{task}' executed with params: {params}",
                    }

# MiniBase を再エクスポート
__all__ = ["MiniBase"]




