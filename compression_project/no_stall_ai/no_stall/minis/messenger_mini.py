"""
messenger_mini.py
メッセンジャーMini（通信係） - Mini同士の情報共有とCommanderへの結果報告を担当

役割：
- Mini同士の情報共有
- Commanderへの結果報告
- 非同期メッセージ管理
- タスクチェーンの橋渡し
"""

import json
import time
import logging
import threading
from typing import Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path
from collections import deque
import requests
from ..mini_base import MiniBase

logger = logging.getLogger("messenger.mini")


class MessengerMini(MiniBase):
    """
    メッセンジャーMini（通信係）
    
    Miniネットワーク内の通信を担当する上位レイヤーMini。
    Mini同士の情報共有、Commanderへの結果報告、非同期メッセージ管理を行う。
    """
    
    # メッセージキュー（FIFO）
    MESSAGE_QUEUE: deque = deque(maxlen=1000)
    # タスクチェーン管理
    TASK_CHAINS: Dict[str, Dict[str, Any]] = {}
    # Commander API URL（デフォルト）
    COMMANDER_API_URL = "http://127.0.0.1:8200"
    
    def __init__(
        self,
        mini_id: Optional[str] = None,
        heartbeat_interval: int = 5,
        hub_api_url: Optional[str] = None,
        commander_api_url: Optional[str] = None,
        message_queue_size: int = 1000,
        task_port: Optional[int] = None,
    ):
        """
        メッセンジャーMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        commander_api_url : str, optional
            Commander APIのURL。Noneの場合はデフォルト値を使用
        message_queue_size : int
            メッセージキューの最大サイズ
        task_port : int, optional
            タスクAPI用のポート番号。Noneの場合はデフォルト値（9000）を使用
        """
        super().__init__(
            mini_id=mini_id or "messenger_mini_001",
            capabilities=["heartbeat", "monitor", "task", "message", "report"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="communication",
            task_port=task_port or 9000,  # デフォルト: 9000
        )
        
        self.commander_api_url = commander_api_url or self.COMMANDER_API_URL
        self.message_queue_size = message_queue_size
        self.message_queue = deque(maxlen=message_queue_size)
        self.task_chains: Dict[str, Dict[str, Any]] = {}
        
        # メッセージ処理用のスレッド
        self._message_processor_running = False
        self._message_processor_thread: Optional[threading.Thread] = None
        
        self.logger.info(
            f"MessengerMini initialized: mini_id={self.mini_id}, "
            f"commander_api_url={self.commander_api_url}"
        )
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクを実行
        
        Parameters
        ----------
        task : str
            タスク名（"send_message", "report_to_commander", "broadcast", "get_message_queue"など）
        params : Dict[str, Any]
            タスクパラメータ
        
        Returns
        -------
        Dict[str, Any]
            タスク実行結果
        """
        if task == "send_message":
            return self._send_message(params)
        elif task == "report_to_commander":
            return self._report_to_commander(params)
        elif task == "broadcast":
            return self._broadcast_message(params)
        elif task == "get_message_queue":
            return self._get_message_queue(params)
        elif task == "create_task_chain":
            return self._create_task_chain(params)
        elif task == "update_task_chain":
            return self._update_task_chain(params)
        elif task == "get_task_chain":
            return self._get_task_chain(params)
        else:
            return super().execute_task(task, params)
    
    def _send_message(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Mini同士のメッセージ送信
        
        Parameters
        ----------
        params : Dict[str, Any]
            - target_mini_id: str (送信先Mini ID)
            - message: Dict[str, Any] (メッセージ内容)
            - priority: int (優先度、デフォルト: 0)
        
        Returns
        -------
        Dict[str, Any]
            送信結果
        """
        target_mini_id = params.get("target_mini_id")
        message = params.get("message", {})
        priority = params.get("priority", 0)
        
        if not target_mini_id:
            return {
                "status": "error",
                "message": "target_mini_id is required"
            }
        
        # Hub API経由でMiniの情報を取得
        try:
            response = requests.get(
                f"{self.hub_api_url}/api/minis/list",
                timeout=5
            )
            response.raise_for_status()
            minis_data = response.json()
            
            if minis_data.get("status") != "ok":
                return {
                    "status": "error",
                    "message": "Failed to get mini list"
                }
            
            minis = minis_data.get("minis", {})
            if target_mini_id not in minis:
                return {
                    "status": "error",
                    "message": f"Mini '{target_mini_id}' not found"
                }
            
            target_mini = minis[target_mini_id]
            host = target_mini.get("host", "127.0.0.1")
            port = target_mini.get("port")
            
            if not port:
                return {
                    "status": "error",
                    "message": f"Mini '{target_mini_id}' does not have a task port"
                }
            
            # メッセージをキューに追加
            message_entry = {
                "timestamp": datetime.now().isoformat(),
                "from_mini_id": self.mini_id,
                "target_mini_id": target_mini_id,
                "message": message,
                "priority": priority,
                "status": "pending"
            }
            self.message_queue.append(message_entry)
            
            # Miniの/task/executeエンドポイントにメッセージを送信
            mini_task_url = f"http://{host}:{port}/task/execute"
            payload = {
                "task": "receive_message",
                "params": {
                    "from_mini_id": self.mini_id,
                    "message": message,
                    "priority": priority
                }
            }
            
            try:
                response = requests.post(mini_task_url, json=payload, timeout=10)
                response.raise_for_status()
                result = response.json()
                
                # メッセージエントリを更新
                message_entry["status"] = "delivered"
                message_entry["delivered_at"] = datetime.now().isoformat()
                
                return {
                    "status": "ok",
                    "message": "Message sent successfully",
                    "result": result
                }
            except requests.exceptions.RequestException as e:
                message_entry["status"] = "failed"
                message_entry["error"] = str(e)
                return {
                    "status": "error",
                    "message": f"Failed to send message to Mini '{target_mini_id}': {e}"
                }
                
        except Exception as e:
            self.logger.error(f"Error sending message: {e}")
            return {
                "status": "error",
                "message": str(e)
            }
    
    def _report_to_commander(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commanderへの結果報告
        
        Parameters
        ----------
        params : Dict[str, Any]
            - report_type: str (レポートタイプ: "task_result", "status", "error"など)
            - data: Dict[str, Any] (レポートデータ)
            - mini_id: str (報告元Mini ID)
        
        Returns
        -------
        Dict[str, Any]
            報告結果
        """
        report_type = params.get("report_type", "task_result")
        data = params.get("data", {})
        mini_id = params.get("mini_id", "unknown")
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "report_type": report_type,
            "from_mini_id": mini_id,
            "messenger_mini_id": self.mini_id,
            "data": data
        }
        
        # Commander APIにレポートを送信
        try:
            # Commanderのエンドポイントを確認（実際の実装に合わせて調整）
            commander_report_url = f"{self.commander_api_url}/api/reports"
            
            response = requests.post(
                commander_report_url,
                json=report,
                timeout=10
            )
            response.raise_for_status()
            
            self.logger.info(f"Report sent to Commander: type={report_type}, from={mini_id}")
            
            return {
                "status": "ok",
                "message": "Report sent to Commander successfully",
                "report_id": response.json().get("report_id") if response.status_code == 200 else None
            }
        except requests.exceptions.RequestException as e:
            self.logger.warning(f"Failed to send report to Commander: {e}")
            # Commanderが利用できない場合でも、レポートをキューに保存
            self.message_queue.append({
                "timestamp": datetime.now().isoformat(),
                "type": "commander_report",
                "status": "pending",
                "report": report
            })
            
            return {
                "status": "queued",
                "message": "Commander unavailable, report queued",
                "error": str(e)
            }
    
    def _broadcast_message(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        全Miniへのブロードキャスト
        
        Parameters
        ----------
        params : Dict[str, Any]
            - message: Dict[str, Any] (メッセージ内容)
            - exclude_minis: List[str] (除外するMini IDのリスト)
            - filter_by_role: str (特定のroleのMiniのみに送信)
        
        Returns
        -------
        Dict[str, Any]
            ブロードキャスト結果
        """
        message = params.get("message", {})
        exclude_minis = params.get("exclude_minis", [])
        filter_by_role = params.get("filter_by_role")
        
        try:
            response = requests.get(
                f"{self.hub_api_url}/api/minis/list",
                timeout=5
            )
            response.raise_for_status()
            minis_data = response.json()
            
            if minis_data.get("status") != "ok":
                return {
                    "status": "error",
                    "message": "Failed to get mini list"
                }
            
            minis = minis_data.get("minis", {})
            results = {}
            success_count = 0
            fail_count = 0
            
            for mini_id, mini_info in minis.items():
                # 除外リストチェック
                if mini_id in exclude_minis:
                    continue
                
                # 自分自身を除外
                if mini_id == self.mini_id:
                    continue
                
                # roleフィルタチェック
                if filter_by_role:
                    mini_role = mini_info.get("role", "general_mini")
                    if mini_role != filter_by_role:
                        continue
                
                # メッセージ送信
                send_result = self._send_message({
                    "target_mini_id": mini_id,
                    "message": message,
                    "priority": params.get("priority", 0)
                })
                
                results[mini_id] = send_result
                if send_result.get("status") == "ok":
                    success_count += 1
                else:
                    fail_count += 1
            
            return {
                "status": "ok",
                "message": f"Broadcast completed: {success_count} success, {fail_count} failed",
                "total": len(results),
                "success": success_count,
                "failed": fail_count,
                "results": results
            }
            
        except Exception as e:
            self.logger.error(f"Error broadcasting message: {e}")
            return {
                "status": "error",
                "message": str(e)
            }
    
    def _get_message_queue(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        メッセージキューの取得
        
        Parameters
        ----------
        params : Dict[str, Any]
            - limit: int (取得件数の上限)
            - status: str (フィルタ: "pending", "delivered", "failed")
        
        Returns
        -------
        Dict[str, Any]
            メッセージキュー
        """
        limit = params.get("limit", 100)
        status_filter = params.get("status")
        
        messages = list(self.message_queue)
        
        # ステータスフィルタ
        if status_filter:
            messages = [msg for msg in messages if msg.get("status") == status_filter]
        
        # 最新のものから取得
        messages = messages[-limit:]
        
        return {
            "status": "ok",
            "count": len(messages),
            "messages": messages
        }
    
    def _create_task_chain(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクチェーンの作成
        
        Parameters
        ----------
        params : Dict[str, Any]
            - chain_id: str (チェーンID、自動生成される場合は省略)
            - tasks: List[Dict[str, Any]] (タスクのリスト)
            - metadata: Dict[str, Any] (メタデータ)
        
        Returns
        -------
        Dict[str, Any]
            チェーン作成結果
        """
        chain_id = params.get("chain_id") or f"chain_{int(time.time())}"
        tasks = params.get("tasks", [])
        metadata = params.get("metadata", {})
        
        chain = {
            "chain_id": chain_id,
            "created_at": datetime.now().isoformat(),
            "tasks": tasks,
            "current_step": 0,
            "status": "pending",
            "metadata": metadata,
            "results": []
        }
        
        self.task_chains[chain_id] = chain
        
        self.logger.info(f"Task chain created: chain_id={chain_id}, tasks={len(tasks)}")
        
        return {
            "status": "ok",
            "message": "Task chain created",
            "chain_id": chain_id,
            "chain": chain
        }
    
    def _update_task_chain(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクチェーンの更新
        
        Parameters
        ----------
        params : Dict[str, Any]
            - chain_id: str (チェーンID)
            - step_result: Dict[str, Any] (ステップの結果)
            - next_step: int (次のステップ番号)
            - status: str (チェーンのステータス)
        
        Returns
        -------
        Dict[str, Any]
            更新結果
        """
        chain_id = params.get("chain_id")
        if not chain_id:
            return {
                "status": "error",
                "message": "chain_id is required"
            }
        
        if chain_id not in self.task_chains:
            return {
                "status": "error",
                "message": f"Task chain '{chain_id}' not found"
            }
        
        chain = self.task_chains[chain_id]
        
        # ステップ結果を追加
        if "step_result" in params:
            chain["results"].append({
                "step": chain["current_step"],
                "result": params["step_result"],
                "timestamp": datetime.now().isoformat()
            })
        
        # 次のステップに進む
        if "next_step" in params:
            chain["current_step"] = params["next_step"]
        
        # ステータス更新
        if "status" in params:
            chain["status"] = params["status"]
        
        chain["updated_at"] = datetime.now().isoformat()
        
        return {
            "status": "ok",
            "message": "Task chain updated",
            "chain": chain
        }
    
    def _get_task_chain(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクチェーンの取得
        
        Parameters
        ----------
        params : Dict[str, Any]
            - chain_id: str (チェーンID)
        
        Returns
        -------
        Dict[str, Any]
            タスクチェーン情報
        """
        chain_id = params.get("chain_id")
        if not chain_id:
            return {
                "status": "error",
                "message": "chain_id is required"
            }
        
        if chain_id not in self.task_chains:
            return {
                "status": "error",
                "message": f"Task chain '{chain_id}' not found"
            }
        
        return {
            "status": "ok",
            "chain": self.task_chains[chain_id]
        }


def main():
    """メッセンジャーMiniの起動"""
    import threading
    
    messenger = MessengerMini()
    messenger.run()


if __name__ == "__main__":
    main()

