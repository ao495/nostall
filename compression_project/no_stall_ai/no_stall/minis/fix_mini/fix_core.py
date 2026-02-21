"""
fix_core.py
FixMini コア - アクションIDベース復旧処理

復旧アクションを実行し、結果をSQLiteに記録する。
"""
from __future__ import annotations

import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from no_stall_ai.no_stall.utils.recovery_log_store import (
        init_db,
        log_event,
        get_action_stats,
        get_recent_events,
    )
except ImportError:
    try:
        from no_stall.utils.recovery_log_store import (
            init_db,
            log_event,
            get_action_stats,
            get_recent_events,
        )
    except ImportError:
        # フォールバック: 相対インポート
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
        from no_stall.utils.recovery_log_store import (
            init_db,
            log_event,
            get_action_stats,
            get_recent_events,
        )


class FixMiniCore:
    """FixMiniのコア処理クラス"""
    
    def __init__(self, nostall_base_dir: Optional[str] = None):
        """
        Parameters
        ----------
        nostall_base_dir : str, optional
            NoStallのベースディレクトリパス
        """
        if nostall_base_dir:
            self.base_dir = Path(nostall_base_dir)
        else:
            # デフォルト: compression_project
            self.base_dir = BASE
        
        # DB初期化
        init_db()

    # --- 公開API（Commander から使う）---

    def execute_recovery_plan(
        self,
        *,
        mini: str,
        error_code: str,
        action: str,
        context: Dict[str, Any],
        detected_by: str = "FixMini",
    ) -> Dict[str, Any]:
        """
        アクションIDに応じて復旧処理を実行し、その結果をSQLiteに記録
        
        Parameters
        ----------
        mini : str
            Mini名（例: "ClarifyMini"）
        error_code : str
            エラーコード（例: "Errno10048"）
        action : str
            アクションID（例: "kill_process_on_port"）
        context : Dict[str, Any]
            アクションに必要なコンテキスト（例: {"port": 8301}）
        detected_by : str
            検出元（例: "ErrorDetectMini"）
        
        Returns
        -------
        Dict[str, Any]
            実行結果
            {
                "success": bool,
                "action": str,
                "duration_ms": int,
                "detail": Dict[str, Any]
            }
        """
        started = datetime.utcnow()
        success = False
        detail: Dict[str, Any] = {}

        try:
            if action == "kill_process_on_port":
                port = int(context.get("port", 0))
                if port == 0:
                    detail = {"error": "port not specified in context"}
                    success = False
                else:
                    detail = self._kill_process_on_port(port)
                    success = detail.get("killed", 0) > 0

            elif action == "restart_mini_service":
                mini_name = context.get("mini_name", "")
                if not mini_name:
                    detail = {"error": "mini_name not specified in context"}
                    success = False
                else:
                    detail = self._restart_mini_service(mini_name)
                    success = detail.get("started", False)

            elif action == "restart_commander":
                detail = self._restart_commander()
                success = detail.get("started", False)

            elif action == "restart_hub":
                detail = self._restart_hub()
                success = detail.get("started", False)

            else:
                detail = {"error": f"unknown action: {action}"}
                success = False

        except Exception as e:
            detail = {"error": repr(e), "exception_type": type(e).__name__}
            success = False

        duration_ms = int((datetime.utcnow() - started).total_seconds() * 1000)

        # SQLiteに記録
        log_event(
            timestamp=started.isoformat(),
            mini=mini,
            error_code=error_code,
            detected_by=detected_by,
            action=action,
            success=success,
            duration_ms=duration_ms,
            meta=detail,
        )

        return {
            "success": success,
            "action": action,
            "duration_ms": duration_ms,
            "detail": detail,
        }

    # --- 実体処理（環境依存部）---

    def _kill_process_on_port(self, port: int) -> Dict[str, Any]:
        """
        Windows前提：netstat + taskkillでポート占有プロセスを殺す
        
        Parameters
        ----------
        port : int
            ポート番号
        
        Returns
        -------
        Dict[str, Any]
            {
                "port": int,
                "killed": int,  # 殺したプロセス数
                "pids": List[int]  # 殺したPIDのリスト
            }
        """
        killed_pids = []

        # netstat -ano | findstr :{port}
        try:
            cmd = f'netstat -ano | findstr ":{port}"'
            result = subprocess.run(
                ["powershell", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=5,
            )
            
            lines = result.stdout.strip().splitlines()
            for line in lines:
                parts = line.split()
                if len(parts) >= 5:
                    pid_str = parts[-1]
                    try:
                        pid = int(pid_str)
                        # taskkill /F /PID {pid}
                        kill_result = subprocess.run(
                            ["taskkill", "/F", "/PID", str(pid)],
                            capture_output=True,
                            text=True,
                            timeout=5,
                        )
                        if kill_result.returncode == 0:
                            killed_pids.append(pid)
                    except (ValueError, subprocess.TimeoutExpired) as e:
                        pass
        except Exception as e:
            return {
                "port": port,
                "killed": 0,
                "pids": [],
                "error": repr(e),
            }

        return {
            "port": port,
            "killed": len(killed_pids),
            "pids": killed_pids,
        }

    def _restart_mini_service(self, mini_name: str) -> Dict[str, Any]:
        """
        指定Miniをuvicornで再起動
        
        Parameters
        ----------
        mini_name : str
            Mini名（例: "ClarifyMini"）
        
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        try:
            import json
            import platform
            
            # commander_config.jsonからMini情報を取得
            config_path = self.base_dir / "no_stall_ai" / "configs" / "commander_config.json"
            if not config_path.exists():
                # フォールバック: compression_project直下
                config_path = self.base_dir / "configs" / "commander_config.json"
            
            if not config_path.exists():
                return {
                    "started": False,
                    "error": "commander_config.json not found",
                    "mini_name": mini_name,
                }
            
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
            
            # "minis"辞書からMini設定を取得
            minis_config = config.get("minis", {})
            if mini_name not in minis_config:
                return {
                    "started": False,
                    "error": f"Mini '{mini_name}' not found in config",
                    "mini_name": mini_name,
                }
            
            mini_config = minis_config[mini_name]
            port = mini_config.get("port")
            module_path = mini_config.get("module", "")
            
            if not port or not module_path:
                return {
                    "started": False,
                    "error": f"Mini '{mini_name}' config incomplete (port or module missing)",
                    "mini_name": mini_name,
                }
            
            # 既存プロセスを終了（ポートで検索）
            if port:
                kill_result = self._kill_process_on_port(port)
                if kill_result.get("killed", 0) > 0:
                    # プロセス終了を少し待つ
                    import time
                    time.sleep(1)
            
            # Miniを起動
            # module_pathの形式: "no_stall_ai.no_stall.minis.clarify_mini.service"
            # uvicorn用に変換: "no_stall.minis.clarify_mini.service:app"
            if "no_stall_ai." in module_path:
                uvicorn_module = module_path.replace("no_stall_ai.", "") + ":app"
            else:
                uvicorn_module = module_path + ":app"
            
            # RulesmanagerMiniの特別処理
            if "rules_manager" in module_path.lower() or mini_name == "RulesmanagerMini":
                # RulesmanagerMiniは直接Pythonモジュールとして実行
                cmd = [sys.executable, "-m", module_path.replace("no_stall_ai.", "")]
            else:
                # 通常のMiniはuvicornで起動
                cmd = [
                    sys.executable,
                    "-m", "uvicorn",
                    uvicorn_module,
                    "--host", "127.0.0.1",
                    "--port", str(port),
                    "--log-level", "warning"
                ]
            
            creation_flags = 0
            if platform.system() == "Windows":
                creation_flags = subprocess.CREATE_NO_WINDOW
            
            proc = subprocess.Popen(
                cmd,
                cwd=str(self.base_dir / "no_stall_ai" if (self.base_dir / "no_stall_ai").exists() else self.base_dir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags
            )
            
            # 起動確認（少し待ってからポートが開いているか確認）
            import time
            import socket
            time.sleep(2)
            
            port_open = False
            for _ in range(5):  # 最大5回試行
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(1)
                    result = sock.connect_ex(('127.0.0.1', port))
                    sock.close()
                    if result == 0:
                        port_open = True
                        break
                except Exception:
                    pass
                time.sleep(1)
            
            return {
                "started": port_open,
                "mini_name": mini_name,
                "port": port,
                "pid": proc.pid,
                "module": module_path,
                "port_open": port_open,
            }
            
        except Exception as e:
            return {
                "started": False,
                "error": repr(e),
                "exception_type": type(e).__name__,
                "mini_name": mini_name,
            }

    def _restart_commander(self) -> Dict[str, Any]:
        """
        Commanderを再起動
        
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        try:
            import json
            import platform
            
            # commander_config.jsonからCommander情報を取得
            config_path = self.base_dir / "no_stall_ai" / "configs" / "commander_config.json"
            if not config_path.exists():
                config_path = self.base_dir / "configs" / "commander_config.json"
            
            commander_port = 8200  # デフォルト
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
                commander_config = config.get("Commander", {})
                commander_port = commander_config.get("port", 8200)
            
            # 既存プロセスを終了（ポートで検索）
            kill_result = self._kill_process_on_port(commander_port)
            if kill_result.get("killed", 0) > 0:
                import time
                time.sleep(2)  # Commander終了を待つ
            
            # Commanderを起動
            # uvicorn no_stall.commander:app --host 127.0.0.1 --port 8200
            cmd = [
                sys.executable,
                "-m", "uvicorn",
                "no_stall.commander:app",
                "--host", "127.0.0.1",
                "--port", str(commander_port),
                "--log-level", "warning"
            ]
            
            creation_flags = 0
            if platform.system() == "Windows":
                creation_flags = subprocess.CREATE_NO_WINDOW
            
            proc = subprocess.Popen(
                cmd,
                cwd=str(self.base_dir / "no_stall_ai" if (self.base_dir / "no_stall_ai").exists() else self.base_dir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags
            )
            
            # 起動確認
            import time
            import socket
            time.sleep(3)  # Commander起動には少し時間がかかる
            
            port_open = False
            for _ in range(10):  # 最大10回試行（Commanderは起動に時間がかかる）
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(1)
                    result = sock.connect_ex(('127.0.0.1', commander_port))
                    sock.close()
                    if result == 0:
                        port_open = True
                        break
                except Exception:
                    pass
                time.sleep(1)
            
            return {
                "started": port_open,
                "service": "Commander",
                "port": commander_port,
                "pid": proc.pid,
                "port_open": port_open,
            }
            
        except Exception as e:
            return {
                "started": False,
                "error": repr(e),
                "exception_type": type(e).__name__,
                "service": "Commander",
            }

    def _restart_hub(self) -> Dict[str, Any]:
        """
        Hubを再起動
        
        Returns
        -------
        Dict[str, Any]
            実行結果
        """
        try:
            import json
            import platform
            
            # commander_config.jsonからHub情報を取得
            config_path = self.base_dir / "no_stall_ai" / "configs" / "commander_config.json"
            if not config_path.exists():
                config_path = self.base_dir / "configs" / "commander_config.json"
            
            hub_port = 8100  # デフォルト
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)
                hub_config = config.get("Hub", {})
                hub_port = hub_config.get("port", 8100)
            
            # 既存プロセスを終了（ポートで検索）
            kill_result = self._kill_process_on_port(hub_port)
            if kill_result.get("killed", 0) > 0:
                import time
                time.sleep(2)  # Hub終了を待つ
            
            # Hubを起動
            # uvicorn no_stall.hub:app --host 127.0.0.1 --port 8100
            cmd = [
                sys.executable,
                "-m", "uvicorn",
                "no_stall.hub:app",
                "--host", "127.0.0.1",
                "--port", str(hub_port),
                "--log-level", "warning"
            ]
            
            creation_flags = 0
            if platform.system() == "Windows":
                creation_flags = subprocess.CREATE_NO_WINDOW
            
            proc = subprocess.Popen(
                cmd,
                cwd=str(self.base_dir / "no_stall_ai" if (self.base_dir / "no_stall_ai").exists() else self.base_dir),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags
            )
            
            # 起動確認
            import time
            import socket
            time.sleep(2)  # Hub起動を待つ
            
            port_open = False
            for _ in range(10):  # 最大10回試行
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.settimeout(1)
                    result = sock.connect_ex(('127.0.0.1', hub_port))
                    sock.close()
                    if result == 0:
                        port_open = True
                        break
                except Exception:
                    pass
                time.sleep(1)
            
            return {
                "started": port_open,
                "service": "Hub",
                "port": hub_port,
                "pid": proc.pid,
                "port_open": port_open,
            }
            
        except Exception as e:
            return {
                "started": False,
                "error": repr(e),
                "exception_type": type(e).__name__,
                "service": "Hub",
            }

