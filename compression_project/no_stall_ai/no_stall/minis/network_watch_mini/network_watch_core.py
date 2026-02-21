"""
network_watch_core.py
NetworkWatchMini のコアロジック
NoStall Network全体のヘルスを監視するMini
"""

import time
import threading
import subprocess
import sys
import os
from pathlib import Path
from typing import Dict, Any, Optional, List
import requests

# mini_baseのインポート（相対インポートを絶対インポートに変更）
try:
    from ..mini_base import MiniBase
except ImportError:
    try:
        from no_stall.mini_base import MiniBase
    except ImportError:
        from no_stall_ai.no_stall.mini_base import MiniBase


class NetworkWatchMini(MiniBase):
    """
    NoStall Network全体のヘルスを監視するMini
    
    - Hub / Commander / Mini群の状態を定期チェック
    - 状態を /status から取得できるように保持
    """
    
    def __init__(
        self,
        mini_id: Optional[str] = None,
        hub_api_url: Optional[str] = None,
        commander_api_url: Optional[str] = None,
        task_port: Optional[int] = None,
        heartbeat_interval: int = 10,
    ):
        """
        NetworkWatchMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            Mini ID。デフォルト: "network_watch_mini_001"
        hub_api_url : str, optional
            Hub APIのURL。デフォルト: "http://127.0.0.1:8100"
        commander_api_url : str, optional
            Commander APIのURL。デフォルト: "http://127.0.0.1:8200"
        task_port : int, optional
            タスクAPI用のポート番号。デフォルト: 9003
        heartbeat_interval : int
            心拍送信間隔（秒）。デフォルト: 10
        """
        super().__init__(
            mini_id=mini_id or "network_watch_mini_001",
            capabilities=["heartbeat", "monitor", "task", "network", "diagnostic"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="monitoring",
            task_port=task_port or 9003,  # デフォルト: 9003
        )
        
        self.commander_api_url = commander_api_url or "http://127.0.0.1:8200"
        
        # 監視状態
        self._lock = threading.Lock()
        self._last_check_time: float = 0.0
        self._last_status: Dict[str, Any] = {}
        self._recent_issues: List[Dict[str, Any]] = []
        
        # 自動復旧設定
        self._auto_recovery_enabled = True
        self._recovery_cooldown: Dict[str, float] = {}  # 復旧のクールダウン（同じサービスを連続で復旧しない）
        self._recovery_cooldown_seconds = 60  # 60秒間は同じサービスを復旧しない
        
        # プロジェクトルートのパスを取得（起動スクリプト用）
        self._project_root = Path(__file__).resolve().parents[3]  # compression_project
        
        # バックグラウンドの監視スレッドを起動
        self._monitor_running = True
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
        
        self.logger.info(
            f"NetworkWatchMini initialized: mini_id={self.mini_id}, "
            f"hub_api_url={self.hub_api_url}, commander_api_url={self.commander_api_url}, "
            f"auto_recovery={'enabled' if self._auto_recovery_enabled else 'disabled'}"
        )
    
    # ==========================================================
    # 監視ループ
    # ==========================================================
    def _monitor_loop(self) -> None:
        """
        Hub / Commander / Mini群を定期的にチェックするループ
        """
        interval = 10  # 秒
        while self._monitor_running:
            try:
                self._run_one_cycle()
            except Exception as e:
                self.logger.exception(f"[NetworkWatchMini] monitor loop error: {e}")
                self._add_issue("monitor_loop_exception", str(e))
            time.sleep(interval)
    
    def _run_one_cycle(self) -> None:
        """1回の監視サイクルを実行"""
        hub_status = self._check_hub()
        commander_status = self._check_commander()
        minis_status = self._check_minis_via_hub(hub_status.get("ok", False))
        
        snapshot = {
            "hub": hub_status,
            "commander": commander_status,
            "minis": minis_status,
        }
        
        with self._lock:
            self._last_check_time = time.time()
            self._last_status = snapshot
        
        # 自動復旧処理（issue検出時）
        if self._auto_recovery_enabled:
            self._handle_detected_issues(hub_status, commander_status, minis_status)
    
    # ==========================================================
    # 個別チェック
    # ==========================================================
    def _check_hub(self) -> Dict[str, Any]:
        """Hub APIのヘルスチェック"""
        url = f"{self.hub_api_url}/health"
        try:
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            data = r.json()
            return {
                "ok": True,
                "url": url,
                "raw": data,
            }
        except Exception as e:
            msg = f"Hub health check failed: {e}"
            self.logger.warning(f"[NetworkWatchMini] {msg}")
            self._add_issue("hub_unreachable", msg)
            return {"ok": False, "url": url, "error": str(e)}
    
    def _check_commander(self) -> Dict[str, Any]:
        """Commander APIのヘルスチェック"""
        url = f"{self.commander_api_url}/health"
        try:
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            data = r.json()
            return {
                "ok": True,
                "url": url,
                "raw": data,
            }
        except Exception as e:
            msg = f"Commander health check failed: {e}"
            self.logger.warning(f"[NetworkWatchMini] {msg}")
            self._add_issue("commander_unreachable", msg)
            return {"ok": False, "url": url, "error": str(e)}
    
    def _check_minis_via_hub(self, hub_ok: bool) -> Dict[str, Any]:
        """Hub経由でMini一覧を取得してチェック"""
        if not hub_ok:
            return {"ok": False, "reason": "hub_not_ok", "minis": {}}
        
        url = f"{self.hub_api_url}/api/minis/list"
        try:
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            data = r.json()
            count = data.get("count", 0)
            minis = data.get("minis", {})
            
            # 必須Miniが揃っているか軽くチェック
            required = [
                "messenger_mini_001",
                "metaprompt_mini_001",
                "rules_manager_mini_001",
            ]
            missing = [m for m in required if m not in minis]
            
            if missing:
                msg = f"Missing minis: {missing}"
                self.logger.warning(f"[NetworkWatchMini] {msg}")
                self._add_issue("minis_missing", msg)
            
            return {
                "ok": True,
                "count": count,
                "minis": {
                    k: {
                        "role": v.get("role"),
                        "status": v.get("status"),
                        "port": v.get("port"),
                    }
                    for k, v in minis.items()
                },
                "missing_required": missing,
            }
        except Exception as e:
            msg = f"Mini list fetch failed: {e}"
            self.logger.warning(f"[NetworkWatchMini] {msg}")
            self._add_issue("minis_list_error", msg)
            return {"ok": False, "url": url, "error": str(e)}
    
    # ==========================================================
    # 状態取得（APIから使う用）
    # ==========================================================
    def get_last_status(self) -> Dict[str, Any]:
        """最後の監視結果を取得"""
        with self._lock:
            return {
                "last_check_time": self._last_check_time,
                "snapshot": self._last_status,
            }
    
    def get_recent_issues(self, limit: int = 20) -> List[Dict[str, Any]]:
        """最近のエラーを取得"""
        with self._lock:
            return list(self._recent_issues[-limit:])
    
    def _add_issue(self, issue_type: str, message: str) -> None:
        """エラーを記録"""
        with self._lock:
            self._recent_issues.append({
                "time": time.time(),
                "type": issue_type,
                "message": message,
            })
            # 過去ログ切り捨て
            if len(self._recent_issues) > 200:
                self._recent_issues = self._recent_issues[-200:]
    
    # ==========================================================
    # 自動復旧機能
    # ==========================================================
    def _handle_detected_issues(
        self,
        hub_status: Dict[str, Any],
        commander_status: Dict[str, Any],
        minis_status: Dict[str, Any]
    ) -> None:
        """検出されたissueを処理して自動復旧を実行"""
        current_time = time.time()
        
        # Hubが落ちている場合
        if not hub_status.get("ok", False):
            if self._can_recover("hub", current_time):
                self.logger.warning("[NetworkWatchMini] Hub unreachable detected, attempting recovery...")
                self._restart_hub()
                self._recovery_cooldown["hub"] = current_time
        
        # Commanderが落ちている場合
        if not commander_status.get("ok", False):
            if self._can_recover("commander", current_time):
                self.logger.warning("[NetworkWatchMini] Commander unreachable detected, attempting recovery...")
                self._restart_commander()
                self._recovery_cooldown["commander"] = current_time
        
        # 必須Miniが欠けている場合
        if minis_status.get("ok", False):
            missing = minis_status.get("missing_required", [])
            for mini_id in missing:
                if self._can_recover(mini_id, current_time):
                    self.logger.warning(f"[NetworkWatchMini] Missing mini detected: {mini_id}, attempting recovery...")
                    self._restart_mini(mini_id)
                    self._recovery_cooldown[mini_id] = current_time
    
    def _can_recover(self, service_name: str, current_time: float) -> bool:
        """復旧可能かどうかをチェック（クールダウン中でないか）"""
        if service_name not in self._recovery_cooldown:
            return True
        
        last_recovery = self._recovery_cooldown[service_name]
        elapsed = current_time - last_recovery
        
        if elapsed >= self._recovery_cooldown_seconds:
            return True
        
        self.logger.debug(
            f"[NetworkWatchMini] Recovery cooldown active for {service_name} "
            f"({int(self._recovery_cooldown_seconds - elapsed)}s remaining)"
        )
        return False
    
    def _kill_process_on_port(self, port: int) -> bool:
        """指定ポートを使用しているプロセスを強制終了（Windows対応）"""
        try:
            if sys.platform == "win32":
                # Windows: netstat -ano | findstr :{port}
                cmd = f'netstat -ano | findstr ":{port}"'
                result = subprocess.run(
                    cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                if result.returncode != 0:
                    self.logger.debug(f"[NetworkWatchMini] No process found on port {port}")
                    return True
                
                # PIDを抽出してkill
                pids = set()
                for line in result.stdout.splitlines():
                    parts = line.split()
                    if len(parts) >= 5:
                        pid = parts[-1]
                        if pid.isdigit():
                            pids.add(pid)
                
                if not pids:
                    self.logger.debug(f"[NetworkWatchMini] No valid PID found for port {port}")
                    return True
                
                # 各PIDをkill
                for pid in pids:
                    try:
                        self.logger.info(f"[NetworkWatchMini] Killing PID={pid} using port {port}")
                        subprocess.run(
                            ["taskkill", "/F", "/PID", pid],
                            capture_output=True,
                            timeout=5
                        )
                        time.sleep(0.5)  # 少し待機
                    except Exception as e:
                        self.logger.warning(f"[NetworkWatchMini] Failed to kill PID {pid}: {e}")
                
                return True
            else:
                # Unix系: lsof -ti:{port} | xargs kill -9
                cmd = f"lsof -ti:{port}"
                result = subprocess.run(
                    cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                
                if result.returncode != 0:
                    self.logger.debug(f"[NetworkWatchMini] No process found on port {port}")
                    return True
                
                pids = result.stdout.strip().split()
                for pid in pids:
                    try:
                        self.logger.info(f"[NetworkWatchMini] Killing PID={pid} using port {port}")
                        subprocess.run(["kill", "-9", pid], timeout=5)
                    except Exception as e:
                        self.logger.warning(f"[NetworkWatchMini] Failed to kill PID {pid}: {e}")
                
                return True
        except Exception as e:
            self.logger.error(f"[NetworkWatchMini] Error killing process on port {port}: {e}")
            return False
    
    def _restart_hub(self) -> None:
        """Hub APIを再起動"""
        self.logger.info("[NetworkWatchMini] [Recovery] Restarting Hub API on port 8100...")
        
        # ポート8100を使用しているプロセスをkill
        self._kill_process_on_port(8100)
        time.sleep(1)
        
        # Hub APIを起動
        try:
            cmd = [
                sys.executable,
                "-m", "uvicorn",
                "no_stall_ai.no_stall.hub_api:app",
                "--host", "127.0.0.1",
                "--port", "8100"
            ]
            
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NEW_CONSOLE
            
            subprocess.Popen(
                cmd,
                cwd=str(self._project_root),
                creationflags=creation_flags
            )
            
            self.logger.info("[NetworkWatchMini] [Recovery] Hub API restart command sent")
            self._add_issue("recovery_hub_restarted", "Hub API restarted automatically")
        except Exception as e:
            self.logger.error(f"[NetworkWatchMini] [Recovery] Failed to restart Hub API: {e}")
            self._add_issue("recovery_hub_failed", f"Failed to restart Hub API: {e}")
    
    def _restart_commander(self) -> None:
        """Commander APIを再起動"""
        self.logger.info("[NetworkWatchMini] [Recovery] Restarting Commander API on port 8200...")
        
        # ポート8200を使用しているプロセスをkill
        self._kill_process_on_port(8200)
        time.sleep(1)
        
        # Commander APIを起動
        try:
            cmd = [
                sys.executable,
                "-m", "uvicorn",
                "no_stall_ai.no_stall.commander_api:app",
                "--host", "127.0.0.1",
                "--port", "8200"
            ]
            
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NEW_CONSOLE
            
            subprocess.Popen(
                cmd,
                cwd=str(self._project_root),
                creationflags=creation_flags
            )
            
            self.logger.info("[NetworkWatchMini] [Recovery] Commander API restart command sent")
            self._add_issue("recovery_commander_restarted", "Commander API restarted automatically")
        except Exception as e:
            self.logger.error(f"[NetworkWatchMini] [Recovery] Failed to restart Commander API: {e}")
            self._add_issue("recovery_commander_failed", f"Failed to restart Commander API: {e}")
    
    def _restart_mini(self, mini_id: str) -> None:
        """指定されたMiniを再起動"""
        # mini_idからポート番号と起動コマンドを決定
        mini_config = {
            "messenger_mini_001": {"port": 9000, "mini_arg": "messenger"},
            "metaprompt_mini_001": {"port": 9001, "mini_arg": "metaprompt"},
            "rules_manager_mini_001": {"port": 9002, "mini_arg": "rules"},
        }
        
        if mini_id not in mini_config:
            self.logger.warning(f"[NetworkWatchMini] [Recovery] Unknown mini_id: {mini_id}")
            return
        
        config = mini_config[mini_id]
        port = config["port"]
        mini_arg = config["mini_arg"]
        
        self.logger.info(f"[NetworkWatchMini] [Recovery] Restarting {mini_id} on port {port}...")
        
        # ポートを使用しているプロセスをkill
        self._kill_process_on_port(port)
        time.sleep(1)
        
        # Miniを起動
        try:
            cmd = [
                sys.executable,
                "-m", "no_stall_ai.no_stall.scripts.start_upper_layer_minis",
                "--mini", mini_arg,
                "--port", str(port)
            ]
            
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NEW_CONSOLE
            
            subprocess.Popen(
                cmd,
                cwd=str(self._project_root),
                creationflags=creation_flags
            )
            
            self.logger.info(f"[NetworkWatchMini] [Recovery] {mini_id} restart command sent")
            self._add_issue(f"recovery_{mini_id}_restarted", f"{mini_id} restarted automatically")
        except Exception as e:
            self.logger.error(f"[NetworkWatchMini] [Recovery] Failed to restart {mini_id}: {e}")
            self._add_issue(f"recovery_{mini_id}_failed", f"Failed to restart {mini_id}: {e}")
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクを実行
        
        Parameters
        ----------
        task : str
            タスク名（"get_status", "get_recent_issues", "restart_service", "enable_auto_recovery", "disable_auto_recovery"など）
        params : Dict[str, Any]
            タスクパラメータ
        
        Returns
        -------
        Dict[str, Any]
            タスク実行結果
        """
        if task == "get_status":
            return {
                "status": "ok",
                "result": self.get_last_status()
            }
        elif task == "get_recent_issues":
            limit = params.get("limit", 20)
            return {
                "status": "ok",
                "result": {
                    "issues": self.get_recent_issues(limit=limit)
                }
            }
        elif task == "restart_service":
            # 手動でサービスを再起動
            service_name = params.get("service_name")
            if service_name == "hub":
                self._restart_hub()
                return {"status": "ok", "message": "Hub restart command sent"}
            elif service_name == "commander":
                self._restart_commander()
                return {"status": "ok", "message": "Commander restart command sent"}
            elif service_name in ["messenger_mini_001", "metaprompt_mini_001", "rules_manager_mini_001"]:
                self._restart_mini(service_name)
                return {"status": "ok", "message": f"{service_name} restart command sent"}
            else:
                return {"status": "error", "message": f"Unknown service: {service_name}"}
        elif task == "enable_auto_recovery":
            self._auto_recovery_enabled = True
            return {"status": "ok", "message": "Auto recovery enabled"}
        elif task == "disable_auto_recovery":
            self._auto_recovery_enabled = False
            return {"status": "ok", "message": "Auto recovery disabled"}
        elif task == "get_auto_recovery_status":
            return {
                "status": "ok",
                "result": {
                    "enabled": self._auto_recovery_enabled,
                    "cooldown_seconds": self._recovery_cooldown_seconds,
                    "cooldowns": dict(self._recovery_cooldown)
                }
            }
        else:
            return super().execute_task(task, params)
    
    def run(self):
        """NetworkWatchMiniを起動（MiniBaseのrunを呼び出す）"""
        self.logger.info(f"NetworkWatchMini starting: mini_id={self.mini_id}")
        # MiniBaseのrun()メソッドを呼び出す（Hub登録、タスクサーバー起動、メインループ）
        try:
            super().run()
        except KeyboardInterrupt:
            self.logger.info("NetworkWatchMini stopping...")
            self._monitor_running = False
            if self._monitor_thread.is_alive():
                self._monitor_thread.join(timeout=5)

