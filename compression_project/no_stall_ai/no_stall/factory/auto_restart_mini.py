"""
auto_restart_mini.py
AutoRestartMini - 自動再起動システム

Commander APIの再起動・ポート監視・健康チェックを行う
"""
from __future__ import annotations

import logging
import subprocess
import time
import signal
import os
import sys
import psutil
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timezone

logger = logging.getLogger("auto_restart_mini")


class AutoRestartMini:
    """
    自動再起動システム
    
    Commander APIや他のサービスを自動で再起動し、
    再起動後の健康チェックを行う
    """
    
    def __init__(
        self,
        commander_port: int = 8000,
        commander_host: str = "0.0.0.0",
        base_dir: Optional[str] = None,
        health_check_timeout: float = 10.0
    ):
        """
        Parameters
        ----------
        commander_port : int
            Commander APIのポート番号（デフォルト: 8000）
        commander_host : str
            Commander APIのホスト（デフォルト: "0.0.0.0"）
        base_dir : Optional[str]
            ベースディレクトリ（デフォルト: "."）
        health_check_timeout : float
            健康チェックのタイムアウト（秒、デフォルト: 10.0）
        """
        self.commander_port = commander_port
        self.commander_host = commander_host
        self.base_dir = Path(base_dir) if base_dir else Path(".")
        self.health_check_timeout = health_check_timeout
        
        # 再起動履歴
        self.restart_history: list = []
        
        logger.info(f"[AutoRestartMini] Initialized (port={commander_port}, host={commander_host})")
    
    def check_port_status(self, port: int) -> Dict[str, Any]:
        """
        ポートの状態をチェック
        
        Parameters
        ----------
        port : int
            チェックするポート番号
        
        Returns
        -------
        Dict[str, Any]
            ポート状態の情報
        """
        try:
            import socket
            
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1.0)
            result = sock.connect_ex(('localhost', port))
            sock.close()
            
            is_open = result == 0
            
            # プロセス情報を取得
            process_info = None
            if is_open:
                try:
                    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                        try:
                            connections = proc.connections()
                            if any(conn.laddr.port == port for conn in connections if conn.status == psutil.CONN_LISTEN):
                                process_info = {
                                    "pid": proc.info['pid'],
                                    "name": proc.info['name'],
                                    "cmdline": ' '.join(proc.info['cmdline']) if proc.info['cmdline'] else None
                                }
                                break
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            continue
                except Exception as e:
                    logger.warning(f"[AutoRestartMini] Failed to get process info: {e}")
            
            return {
                "port": port,
                "is_open": is_open,
                "process_info": process_info,
                "checked_at": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"[AutoRestartMini] Port check failed: {e}", exc_info=True)
            return {
                "port": port,
                "is_open": False,
                "error": str(e),
                "checked_at": datetime.now(timezone.utc).isoformat()
            }
    
    def check_commander_health(self, timeout: Optional[float] = None) -> Dict[str, Any]:
        """
        Commander APIの健康状態をチェック
        
        Parameters
        ----------
        timeout : Optional[float]
            タイムアウト（秒、Noneの場合はデフォルト値を使用）
        
        Returns
        -------
        Dict[str, Any]
            健康状態の情報
        """
        timeout = timeout or self.health_check_timeout
        start_time = time.time()
        
        try:
            import requests
            
            url = f"http://localhost:{self.commander_port}/health"
            
            try:
                response = requests.get(url, timeout=timeout)
                elapsed = time.time() - start_time
                
                return {
                    "status": "healthy" if response.status_code == 200 else "unhealthy",
                    "http_status": response.status_code,
                    "response_time_ms": elapsed * 1000,
                    "url": url,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
            except requests.exceptions.Timeout:
                return {
                    "status": "timeout",
                    "response_time_ms": timeout * 1000,
                    "url": url,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
            except requests.exceptions.ConnectionError:
                return {
                    "status": "not_responding",
                    "url": url,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
            except Exception as e:
                return {
                    "status": "error",
                    "error": str(e),
                    "url": url,
                    "checked_at": datetime.now(timezone.utc).isoformat()
                }
                
        except Exception as e:
            logger.error(f"[AutoRestartMini] Health check failed: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "checked_at": datetime.now(timezone.utc).isoformat()
            }
    
    def find_commander_process(self) -> Optional[Dict[str, Any]]:
        """
        Commander APIプロセスを検索
        
        Returns
        -------
        Optional[Dict[str, Any]]
            プロセス情報（見つからない場合はNone）
        """
        try:
            port_status = self.check_port_status(self.commander_port)
            
            if port_status.get("is_open") and port_status.get("process_info"):
                return port_status["process_info"]
            
            # ポートが開いていない場合、uvicornプロセスを検索
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = proc.info.get('cmdline', [])
                    if cmdline:
                        cmdline_str = ' '.join(cmdline)
                        if 'uvicorn' in cmdline_str and 'commander_api' in cmdline_str:
                            return {
                                "pid": proc.info['pid'],
                                "name": proc.info['name'],
                                "cmdline": cmdline_str
                            }
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            return None
            
        except Exception as e:
            logger.error(f"[AutoRestartMini] Process search failed: {e}", exc_info=True)
            return None
    
    def stop_commander(self, force: bool = False) -> Dict[str, Any]:
        """
        Commander APIを停止
        
        Parameters
        ----------
        force : bool
            強制停止するか（デフォルト: False）
        
        Returns
        -------
        Dict[str, Any]
            停止結果
        """
        start_time = time.time()
        
        try:
            process_info = self.find_commander_process()
            
            if not process_info:
                return {
                    "status": "not_running",
                    "message": "Commander process not found",
                    "execution_time_ms": (time.time() - start_time) * 1000
                }
            
            pid = process_info["pid"]
            
            try:
                if force:
                    # 強制停止
                    if sys.platform == "win32":
                        subprocess.run(["taskkill", "/F", "/PID", str(pid)], check=True)
                    else:
                        os.kill(pid, signal.SIGKILL)
                else:
                    # 通常停止（SIGTERM）
                    if sys.platform == "win32":
                        subprocess.run(["taskkill", "/PID", str(pid)], check=True)
                    else:
                        os.kill(pid, signal.SIGTERM)
                
                # プロセスが停止するまで待機
                max_wait = 5.0
                wait_start = time.time()
                while time.time() - wait_start < max_wait:
                    try:
                        psutil.Process(pid)
                        time.sleep(0.1)
                    except psutil.NoSuchProcess:
                        break
                
                return {
                    "status": "stopped",
                    "pid": pid,
                    "force": force,
                    "execution_time_ms": (time.time() - start_time) * 1000,
                    "stopped_at": datetime.now(timezone.utc).isoformat()
                }
                
            except Exception as e:
                return {
                    "status": "error",
                    "pid": pid,
                    "error": str(e),
                    "execution_time_ms": (time.time() - start_time) * 1000
                }
                
        except Exception as e:
            logger.error(f"[AutoRestartMini] Stop failed: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "execution_time_ms": (time.time() - start_time) * 1000
            }
    
    def start_commander(self) -> Dict[str, Any]:
        """
        Commander APIを起動
        
        Returns
        -------
        Dict[str, Any]
            起動結果
        """
        start_time = time.time()
        
        try:
            # 既に起動しているかチェック
            port_status = self.check_port_status(self.commander_port)
            if port_status.get("is_open"):
                health = self.check_commander_health()
                if health.get("status") == "healthy":
                    return {
                        "status": "already_running",
                        "message": "Commander is already running and healthy",
                        "port_status": port_status,
                        "health": health,
                        "execution_time_ms": (time.time() - start_time) * 1000
                    }
            
            # 起動コマンドを構築
            cmd = [
                sys.executable,
                "-m",
                "uvicorn",
                "no_stall.commander_api:app",
                "--host", self.commander_host,
                "--port", str(self.commander_port)
            ]
            
            # バックグラウンドで起動
            if sys.platform == "win32":
                # Windows: CREATE_NEW_PROCESS_GROUPを使用
                process = subprocess.Popen(
                    cmd,
                    cwd=str(self.base_dir),
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
            else:
                # Unix系: 通常の起動
                process = subprocess.Popen(
                    cmd,
                    cwd=str(self.base_dir),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True
                )
            
            # 起動を待機
            wait_time = 0.0
            max_wait = 10.0
            while wait_time < max_wait:
                time.sleep(0.5)
                wait_time += 0.5
                
                health = self.check_commander_health(timeout=2.0)
                if health.get("status") == "healthy":
                    return {
                        "status": "started",
                        "pid": process.pid,
                        "health": health,
                        "wait_time_ms": wait_time * 1000,
                        "execution_time_ms": (time.time() - start_time) * 1000,
                        "started_at": datetime.now(timezone.utc).isoformat()
                    }
            
            return {
                "status": "started_but_unhealthy",
                "pid": process.pid,
                "message": "Process started but health check failed",
                "wait_time_ms": wait_time * 1000,
                "execution_time_ms": (time.time() - start_time) * 1000
            }
            
        except Exception as e:
            logger.error(f"[AutoRestartMini] Start failed: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "execution_time_ms": (time.time() - start_time) * 1000
            }
    
    def restart_commander(self, force: bool = False, wait_for_health: bool = True) -> Dict[str, Any]:
        """
        Commander APIを再起動
        
        Parameters
        ----------
        force : bool
            強制停止するか（デフォルト: False）
        wait_for_health : bool
            再起動後に健康チェックを待つか（デフォルト: True）
        
        Returns
        -------
        Dict[str, Any]
            再起動結果
        """
        start_time = time.time()
        restart_id = f"restart_{int(time.time())}"
        
        try:
            # 1. 停止
            stop_result = self.stop_commander(force=force)
            
            # 停止に失敗した場合
            if stop_result.get("status") == "error":
                return {
                    "status": "error",
                    "restart_id": restart_id,
                    "stage": "stop",
                    "error": stop_result.get("error"),
                    "execution_time_ms": (time.time() - start_time) * 1000
                }
            
            # 停止を待機
            time.sleep(1.0)
            
            # 2. 起動
            start_result = self.start_commander()
            
            if start_result.get("status") == "error":
                return {
                    "status": "error",
                    "restart_id": restart_id,
                    "stage": "start",
                    "stop_result": stop_result,
                    "error": start_result.get("error"),
                    "execution_time_ms": (time.time() - start_time) * 1000
                }
            
            # 3. 健康チェック
            health_status = None
            if wait_for_health:
                max_health_wait = 15.0
                health_wait_start = time.time()
                
                while time.time() - health_wait_start < max_health_wait:
                    health = self.check_commander_health()
                    if health.get("status") == "healthy":
                        health_status = health
                        break
                    time.sleep(1.0)
            
            result = {
                "status": "completed",
                "restart_id": restart_id,
                "stop_result": stop_result,
                "start_result": start_result,
                "health_status": health_status,
                "execution_time_ms": (time.time() - start_time) * 1000,
                "completed_at": datetime.now(timezone.utc).isoformat()
            }
            
            # 履歴に記録
            self.restart_history.append(result)
            
            logger.info(f"[AutoRestartMini] Restart completed: {restart_id} ({result['execution_time_ms']:.1f}ms)")
            
            return result
            
        except Exception as e:
            logger.error(f"[AutoRestartMini] Restart failed: {e}", exc_info=True)
            return {
                "status": "error",
                "restart_id": restart_id,
                "error": str(e),
                "execution_time_ms": (time.time() - start_time) * 1000
            }
    
    def get_status(self) -> Dict[str, Any]:
        """
        現在の状態を取得
        
        Returns
        -------
        Dict[str, Any]
            状態情報
        """
        port_status = self.check_port_status(self.commander_port)
        health = self.check_commander_health()
        process_info = self.find_commander_process()
        
        return {
            "status": "ok",
            "commander_port": self.commander_port,
            "commander_host": self.commander_host,
            "port_status": port_status,
            "health": health,
            "process_info": process_info,
            "restart_count": len(self.restart_history),
            "last_restart": self.restart_history[-1] if self.restart_history else None,
            "checked_at": datetime.now(timezone.utc).isoformat()
        }



