"""
connectivity.py
Mini Connectivity Checker - Mini の通信・導通チェック機能

稼働Miniの一覧取得、疎通チェック、全体導通チェックを実行する。
"""
import logging
import os
import requests
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime

# ====== ログ設定 ======
# 詳細ログモード（True: 詳細出力, False: 軽量出力）
VERBOSE_LOG = True  # 環境変数 VERBOSE_LOG で上書き可能

if "VERBOSE_LOG" in os.environ:
    VERBOSE_LOG = os.environ["VERBOSE_LOG"].lower() in ("true", "1", "yes")


@dataclass
class ConnectivityResult:
    """導通チェック結果"""
    status: str  # "ok" | "error" | "partial"
    timestamp: str
    total_minis: int
    available_minis: int
    failed_minis: int
    mini_details: List[Dict[str, Any]]
    overall_path_check: Dict[str, Any]
    error_summary: Optional[str] = None
    error_type: Optional[str] = None  # "hub_unreachable" | "no_minis" | "partial_failure" | None
    message: Optional[str] = None
    # Mini タイプ別の統計
    clarify_minis: int = 0
    commit_minis: int = 0
    judge_minis: int = 0
    other_minis: int = 0
    
    def to_dict(self) -> dict:
        """辞書形式に変換"""
        return asdict(self)


class ConnectivityChecker:
    """
    Mini Connectivity Checker
    
    稼働Miniの一覧取得、疎通チェック、全体導通チェックを実行する。
    """
    
    def __init__(
        self,
        hub_api_url: str = "http://127.0.0.1:8100",
        timeout: float = 5.0,
        logger: Optional[logging.Logger] = None
    ):
        """
        初期化
        
        Parameters
        ----------
        hub_api_url : str
            Hub API の URL（デフォルト: "http://127.0.0.1:8100"）
        timeout : float
            タイムアウト（秒）（デフォルト: 5.0）
        logger : logging.Logger, optional
            ロガー。None の場合は自動生成
        """
        self.hub_api_url = hub_api_url
        self.timeout = timeout
        if logger is None:
            self.logger = logging.getLogger(__name__)
        else:
            self.logger = logger
        if VERBOSE_LOG:
            self.logger.info(f"ConnectivityChecker initialized: hub_api_url={hub_api_url}")
        else:
            self.logger.info("ConnectivityChecker initialized")
    
    def get_mini_list(self) -> Dict[str, Any]:
        """
        稼働Miniの一覧を取得
        
        Returns
        -------
        Dict[str, Any]
            Mini一覧のレスポンス
            - status: "ok" | "error"
            - minis: Dict[str, Dict] (mini_id -> mini_info)
            - error: str (エラー時)
            - error_type: str (エラー時: "hub_unreachable" | "timeout" | "other")
        """
        try:
            url = f"{self.hub_api_url}/api/minis/list"
            resp = requests.get(url, timeout=self.timeout)
            resp.encoding = "utf-8"
            resp.raise_for_status()
            data = resp.json()
            return data
        except requests.exceptions.ConnectionError:
            self.logger.error(f"Hub API connection error: {self.hub_api_url}")
            return {
                "status": "error",
                "minis": {},
                "error": "Hub API is not reachable",
                "error_type": "hub_unreachable"
            }
        except requests.exceptions.Timeout:
            self.logger.error(f"Hub API timeout: {self.hub_api_url}")
            return {
                "status": "error",
                "minis": {},
                "error": "Hub API timeout",
                "error_type": "timeout"
            }
        except Exception as e:
            self.logger.error(f"Failed to get mini list: {e}")
            return {
                "status": "error",
                "minis": {},
                "error": str(e),
                "error_type": "other"
            }
    
    def check_mini_endpoint(
        self,
        mini_id: str,
        mini_info: Dict[str, Any],
        endpoint: str
    ) -> Dict[str, Any]:
        """
        Mini の特定エンドポイントをチェック
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        mini_info : Dict[str, Any]
            Mini情報（host, port を含む）
        endpoint : str
            チェックするエンドポイント（"ping", "clarify", "commit"）
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        host = mini_info.get("host", "127.0.0.1")
        port = mini_info.get("port", 8000)
        base_url = f"http://{host}:{port}"
        
        result = {
            "mini_id": mini_id,
            "endpoint": endpoint,
            "status": "error",
            "response_time_ms": None,
            "error": None,
        }
        
        try:
            start_time = time.time()
            
            if endpoint == "ping":
                # シンプルな ping チェック（存在するエンドポイントを使用）
                url = f"{base_url}/api/minis/ping"
            elif endpoint == "clarify":
                # Clarify エンドポイントのチェック
                url = f"{base_url}/api/minis/task"
                payload = {
                    "mini_id": mini_id,
                    "task": "clarify",
                    "params": {"text": "test", "operation": "summarize"}
                }
            elif endpoint == "commit":
                # Commit エンドポイントのチェック
                url = f"{base_url}/api/minis/task"
                payload = {
                    "mini_id": mini_id,
                    "task": "commit",
                    "params": {"operation": "summarize", "content": "test"}
                }
            else:
                result["error"] = f"Unknown endpoint: {endpoint}"
                return result
            
            if endpoint in ["clarify", "commit"]:
                resp = requests.post(url, json=payload, timeout=self.timeout)
            else:
                resp = requests.get(url, timeout=self.timeout)
            
            resp.encoding = "utf-8"
            resp.raise_for_status()
            
            response_time_ms = (time.time() - start_time) * 1000.0
            result["status"] = "ok"
            result["response_time_ms"] = round(response_time_ms, 2)
            result["response_status"] = resp.status_code
            
        except requests.exceptions.Timeout:
            result["error"] = "timeout"
        except requests.exceptions.ConnectionError:
            result["error"] = "connection_error"
        except Exception as e:
            result["error"] = str(e)
        
        return result
    
    def check_mini_connectivity(self, mini_id: str, mini_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Mini の全エンドポイントをチェック
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        mini_info : Dict[str, Any]
            Mini情報（heartbeat 情報を含む）
        
        Returns
        -------
        Dict[str, Any]
            Mini の導通チェック結果（heartbeat 情報を含む）
        """
        if VERBOSE_LOG:
            self.logger.debug(f"Checking connectivity for mini: {mini_id}")
        
        endpoints = ["ping", "clarify", "commit"]
        endpoint_results = {}
        
        for endpoint in endpoints:
            endpoint_results[endpoint] = self.check_mini_endpoint(mini_id, mini_info, endpoint)
        
        # 全体ステータスを判定
        ok_count = sum(1 for r in endpoint_results.values() if r.get("status") == "ok")
        total_count = len(endpoints)
        
        if ok_count == total_count:
            overall_status = "ok"
        elif ok_count > 0:
            overall_status = "partial"
        else:
            overall_status = "error"
        
        # Heartbeat 情報を取得
        mini_type = mini_info.get("mini_type") or mini_info.get("type", "unknown")
        last_success_at = mini_info.get("last_success_at") or mini_info.get("last_success")
        heartbeat_info = {
            "mini_id": mini_id,
            "mini_type": mini_type,
            "last_success_at": last_success_at,
            "capabilities": mini_info.get("capabilities", []),
            "health": mini_info.get("health", "unknown")
        }
        
        return {
            "mini_id": mini_id,
            "status": overall_status,
            "endpoints": endpoint_results,
            "ok_count": ok_count,
            "total_count": total_count,
            "heartbeat": heartbeat_info,
        }
    
    def check_commander_to_mini_path(
        self,
        mini_id: str,
        mini_info: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Commander → Mini → AI の一連経路をチェック
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        mini_info : Dict[str, Any]
            Mini情報
        
        Returns
        -------
        Dict[str, Any]
            経路チェック結果
        """
        if VERBOSE_LOG:
            self.logger.debug(f"Checking Commander → Mini → AI path for: {mini_id}")
        
        result = {
            "mini_id": mini_id,
            "path": "commander → mini → ai",
            "status": "error",
            "steps": [],
            "error": None,
        }
        
        try:
            # Step 1: Commander → Mini の疎通
            step1 = self.check_mini_endpoint(mini_id, mini_info, "ping")
            result["steps"].append({
                "step": 1,
                "description": "Commander → Mini ping",
                "status": step1.get("status"),
                "response_time_ms": step1.get("response_time_ms"),
            })
            
            if step1.get("status") != "ok":
                result["error"] = "Step 1 failed: Mini ping"
                return result
            
            # Step 2: Mini → AI の疎通（commit タスクで確認）
            step2 = self.check_mini_endpoint(mini_id, mini_info, "commit")
            result["steps"].append({
                "step": 2,
                "description": "Mini → AI commit",
                "status": step2.get("status"),
                "response_time_ms": step2.get("response_time_ms"),
            })
            
            if step2.get("status") != "ok":
                result["error"] = "Step 2 failed: Mini → AI commit"
                return result
            
            result["status"] = "ok"
            
        except Exception as e:
            result["error"] = str(e)
        
        return result
    
    def check_overall_connectivity(self) -> ConnectivityResult:
        """
        全体導通チェックを実行
        
        Returns
        -------
        ConnectivityResult
            全体導通チェック結果
        """
        if VERBOSE_LOG:
            self.logger.info("[ConnectivityChecker] Starting overall connectivity check")
        
        timestamp = datetime.now().isoformat()
        mini_details = []
        path_checks = []
        
        # Mini一覧を取得
        mini_list_response = self.get_mini_list()
        
        if mini_list_response.get("status") == "error":
            error_type = mini_list_response.get("error_type", "unknown")
            error_message = mini_list_response.get("error", "Unknown error")
            return ConnectivityResult(
                status="error",
                timestamp=timestamp,
                total_minis=0,
                available_minis=0,
                failed_minis=0,
                mini_details=[],
                overall_path_check={},
                error_summary=f"Failed to get mini list: {error_message}",
                error_type=error_type,
                message=error_message
            )
        
        minis = mini_list_response.get("minis", {})
        total_minis = len(minis)
        available_minis = 0
        failed_minis = 0
        
        # 各Miniをチェック
        for mini_id, mini_info in minis.items():
            mini_result = self.check_mini_connectivity(mini_id, mini_info)
            mini_details.append(mini_result)
            
            if mini_result["status"] == "ok":
                available_minis += 1
            elif mini_result["status"] == "error":
                failed_minis += 1
            
            # 経路チェックも実行
            path_result = self.check_commander_to_mini_path(mini_id, mini_info)
            path_checks.append(path_result)
        
        # 全体ステータスを判定
        if available_minis == total_minis and total_minis > 0:
            overall_status = "ok"
        elif available_minis > 0:
            overall_status = "partial"
        else:
            overall_status = "error"
        
        # 経路チェックのサマリー
        path_ok_count = sum(1 for p in path_checks if p.get("status") == "ok")
        overall_path_check = {
            "status": "ok" if path_ok_count == total_minis else "partial",
            "total_paths": total_minis,
            "ok_paths": path_ok_count,
            "failed_paths": total_minis - path_ok_count,
            "details": path_checks,
        }
        
        error_summary = None
        error_type = None
        message = None
        
        if overall_status != "ok":
            failed_list = [m["mini_id"] for m in mini_details if m["status"] == "error"]
            if failed_list:
                error_summary = f"Failed minis: {', '.join(failed_list)}"
            
            # エラータイプの判定
            if total_minis == 0:
                error_type = "no_minis"
                message = "No minis available"
            elif available_minis == 0:
                error_type = "all_minis_failed"
                message = f"All {total_minis} minis failed"
            else:
                error_type = "partial_failure"
                message = f"{failed_minis} out of {total_minis} minis failed"
        
        # Mini タイプ別の統計を計算（heartbeat 情報から取得）
        clarify_minis = 0
        commit_minis = 0
        judge_minis = 0
        other_minis = 0
        
        for mini_detail in mini_details:
            if mini_detail.get("status") == "ok":
                heartbeat = mini_detail.get("heartbeat", {})
                mini_type = heartbeat.get("mini_type", "").lower() if heartbeat else ""
                mini_id = mini_detail.get("mini_id", "")
                
                # heartbeat 情報からタイプを取得、なければ mini_id から推測
                if not mini_type:
                    if "clarify" in mini_id.lower():
                        mini_type = "clarify"
                    elif "commit" in mini_id.lower():
                        mini_type = "commit"
                    elif "judge" in mini_id.lower():
                        mini_type = "judge"
                    else:
                        mini_type = "other"
                
                if "clarify" in mini_type:
                    clarify_minis += 1
                elif "commit" in mini_type:
                    commit_minis += 1
                elif "judge" in mini_type:
                    judge_minis += 1
                else:
                    other_minis += 1
        
        result = ConnectivityResult(
            status=overall_status,
            timestamp=timestamp,
            total_minis=total_minis,
            available_minis=available_minis,
            failed_minis=failed_minis,
            mini_details=mini_details,
            overall_path_check=overall_path_check,
            error_summary=error_summary,
            error_type=error_type,
            message=message,
            clarify_minis=clarify_minis,
            commit_minis=commit_minis,
            judge_minis=judge_minis,
            other_minis=other_minis
        )
        
        if VERBOSE_LOG:
            self.logger.info(
                f"[ConnectivityChecker] Check completed: "
                f"status={overall_status}, available={available_minis}/{total_minis}, "
                f"Clarify={clarify_minis}, Commit={commit_minis}"
            )
        else:
            self.logger.info(
                f"[ConnectivityChecker] Check completed: "
                f"status={overall_status}, available={available_minis}/{total_minis}"
            )
        
        return result

