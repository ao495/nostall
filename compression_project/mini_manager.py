"""
mini_manager.py
NoStall Mini Manager - Miniノードの管理・監視ツール

Miniノードの起動、停止、ステータス確認、自動再起動を提供します。
"""
import argparse
import subprocess
import sys
import time
import requests
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import json

# プロジェクトルートをベースディレクトリとして設定
BASE_DIR = Path(__file__).parent

# 設定
HUB_URL = "http://127.0.0.1:8100"
SCRIPTS_DIR = BASE_DIR / "scripts"
MINI_SERVICES_DIR = BASE_DIR / "no_stall_ai" / "no_stall" / "mini_services"
LOGS_DIR = BASE_DIR / "no_stall_ai" / "no_stall" / "logs"
MANUAL_STOP_DIR = BASE_DIR / "manual_stop"


class MiniManager:
    """Miniノード管理クラス"""
    
    def __init__(self):
        """初期化"""
        self.scripts_dir = SCRIPTS_DIR
        self.hub_url = HUB_URL
        self.running_processes: Dict[str, subprocess.Popen] = {}
    
    def ensure_hub_running(self, retries: int = 5, wait: float = 1.0) -> bool:
        """
        Hubが起動していることを確認し、起動していない場合は自動起動する
        
        Parameters
        ----------
        retries : int
            リトライ回数（デフォルト: 5）
        wait : float
            リトライ間隔（秒、デフォルト: 1.0）
        
        Returns
        -------
        bool
            Hubが正常に起動している場合True、それ以外False
        """
        # ヘルスチェック用エンドポイントのリスト（優先順位順）
        health_endpoints = [
            f"{self.hub_url}/health",
            f"{self.hub_url}/cluster/metrics",
            f"{self.hub_url}/commander/minis/status"
        ]
        
        # まず既存のHubが起動しているかチェック
        for endpoint in health_endpoints:
            try:
                resp = requests.get(endpoint, timeout=2)
                if resp.status_code == 200:
                    print(f"[MiniManager] Hub is already running at {self.hub_url}")
                    return True
            except Exception:
                continue
        
        # Hubが起動していない場合、自動起動を試みる
        print(f"[MiniManager] Hub not running, starting Hub...")
        
        try:
            # プロジェクトルートを取得
            project_root = BASE_DIR
            
            # uvicornコマンドを構築
            uvicorn_cmd = [
                "python",
                "-m", "uvicorn",
                "no_stall_ai.no_stall.hub_api:app",
                "--host", "127.0.0.1",
                "--port", "8100"
            ]
            
            # Windowsの場合、新しいコンソールウィンドウで起動
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NEW_CONSOLE
            
            # Hubを起動
            process = subprocess.Popen(
                uvicorn_cmd,
                cwd=str(project_root),
                creationflags=creation_flags
            )
            
            print(f"[MiniManager] Hub process started (PID: {process.pid})")
            
            # Hubが起動するまで待機（最大10-15秒）
            max_wait_time = 15.0
            elapsed_time = 0.0
            
            while elapsed_time < max_wait_time:
                time.sleep(wait)
                elapsed_time += wait
                
                # ヘルスチェック
                for endpoint in health_endpoints:
                    try:
                        resp = requests.get(endpoint, timeout=2)
                        if resp.status_code == 200:
                            print(f"[MiniManager] Hub became healthy at {self.hub_url}")
                            return True
                    except Exception:
                        continue
            
            # タイムアウト
            print(f"[MiniManager] Failed to start Hub within {max_wait_time} seconds")
            return False
            
        except Exception as e:
            print(f"[MiniManager] Failed to start Hub: {e}")
            return False
    
    def discover_minis(self) -> Dict[str, Path]:
        """
        既存のMiniノードを発見
        
        Returns
        -------
        Dict[str, Path]
            mini_id -> script_path のマッピング
        """
        minis = {}
        
        if not self.scripts_dir.exists():
            return minis
        
        # scripts/run_mini_*.ps1 をスキャン
        for script_path in self.scripts_dir.glob("run_mini_*.ps1"):
            # ファイル名からmini_idを抽出（例: run_mini_commit_001.ps1 -> mini_commit_001）
            script_name = script_path.stem  # run_mini_commit_001
            if script_name.startswith("run_"):
                mini_id = script_name[4:]  # mini_commit_001
                minis[mini_id] = script_path
        
        return minis
    
    def get_hub_status(self) -> Dict:
        """
        HubからMiniステータスを取得
        
        Returns
        -------
        Dict
            Hubステータス情報
        """
        try:
            resp = requests.get(f"{self.hub_url}/commander/minis/status", timeout=5)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "minis": []
            }
    
    def check_mini_health(self, mini_id: str, port: Optional[int] = None) -> Tuple[bool, str]:
        """
        Miniのヘルスチェック
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        port : int, optional
            ポート番号（指定されない場合はHubから取得を試みる）
        
        Returns
        -------
        Tuple[bool, str]
            (健康かどうか, メッセージ)
        """
        # ポートが指定されていない場合、Hubから取得を試みる
        if port is None:
            hub_status = self.get_hub_status()
            if hub_status.get("status") == "ok":
                for mini in hub_status.get("minis", []):
                    if mini.get("mini_id") == mini_id:
                        # endpointsからポートを抽出
                        endpoints = mini.get("endpoints", {})
                        health_url = endpoints.get("health")
                        if health_url:
                            try:
                                resp = requests.get(health_url, timeout=2)
                                if resp.status_code == 200:
                                    return True, "healthy"
                                else:
                                    return False, f"health check returned {resp.status_code}"
                            except Exception as e:
                                return False, f"health check failed: {e}"
                        break
        
        # ポートが指定されている場合
        if port:
            try:
                health_url = f"http://127.0.0.1:{port}/health"
                resp = requests.get(health_url, timeout=2)
                if resp.status_code == 200:
                    return True, "healthy"
                else:
                    return False, f"health check returned {resp.status_code}"
            except Exception as e:
                return False, f"health check failed: {e}"
        
        return False, "port not found"
    
    def start_mini(self, mini_id: str) -> bool:
        """
        Miniを起動
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        
        Returns
        -------
        bool
            成功した場合True
        """
        # Hubが起動していることを確認（必要に応じて自動起動）
        if not self.ensure_hub_running():
            print(f"[ERROR] Failed to ensure Hub is running, aborting Mini start")
            return False
        
        minis = self.discover_minis()
        
        if mini_id not in minis:
            print(f"[ERROR] Mini '{mini_id}' not found in scripts directory")
            return False
        
        script_path = minis[mini_id]
        
        # 既に起動中かチェック
        if mini_id in self.running_processes:
            process = self.running_processes[mini_id]
            if process.poll() is None:  # プロセスが実行中
                print(f"[WARN] Mini '{mini_id}' is already running (PID: {process.pid})")
                return True
        
        try:
            # PowerShellスクリプトを実行
            log_file = LOGS_DIR / f"{mini_id}.log"
            LOGS_DIR.mkdir(parents=True, exist_ok=True)
            
            with open(log_file, "w", encoding="utf-8") as log:
                process = subprocess.Popen(
                    [
                        "powershell",
                        "-ExecutionPolicy", "Bypass",
                        "-File", str(script_path)
                    ],
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == "win32" else 0
                )
            
            self.running_processes[mini_id] = process
            print(f"[OK] Started Mini '{mini_id}' (PID: {process.pid})")
            return True
        
        except Exception as e:
            print(f"[ERROR] Failed to start Mini '{mini_id}': {e}")
            return False
    
    def start_all(self) -> int:
        """
        すべてのMiniを起動
        
        Returns
        -------
        int
            起動したMiniの数
        """
        # Hubが起動していることを確認（必要に応じて自動起動）
        if not self.ensure_hub_running():
            print(f"[ERROR] Failed to ensure Hub is running, aborting Mini start")
            return 0
        
        minis = self.discover_minis()
        
        if not minis:
            print("[WARN] No Mini scripts found in scripts directory")
            return 0
        
        print(f"[START] Starting {len(minis)} Mini(s)...")
        print()
        
        started_count = 0
        
        for mini_id, script_path in minis.items():
            if self.start_mini(mini_id):
                started_count += 1
                time.sleep(1)  # 起動間隔
        
        print()
        print(f"[OK] Started {started_count}/{len(minis)} Mini(s)")
        
        return started_count
    
    def show_status(self):
        """ステータスを表示"""
        minis = self.discover_minis()
        hub_status = self.get_hub_status()
        
        print("=" * 80)
        print("NoStall Mini Manager - Status")
        print("=" * 80)
        print()
        
        # Hub接続状態
        if hub_status.get("status") == "ok":
            print(f"[OK] Hub: Connected ({self.hub_url})")
            print(f"   Total Minis: {hub_status.get('total', 0)}")
            print(f"   Available: {hub_status.get('available', 0)}")
            print(f"   Busy: {hub_status.get('busy', 0)}")
            print(f"   Error: {hub_status.get('error', 0)}")
        else:
            print(f"[WARN] Hub: Not connected ({self.hub_url})")
            if "error" in hub_status:
                print(f"   Error: {hub_status['error']}")
        
        print()
        print("-" * 80)
        print(f"{'Mini ID':<25} {'Script':<30} {'Hub Status':<15} {'Health':<15}")
        print("-" * 80)
        
        if not minis:
            print("  (No Mini scripts found)")
        else:
            # Hubに登録されているMiniのマップを作成
            registered_minis = {}
            if hub_status.get("status") == "ok":
                for mini in hub_status.get("minis", []):
                    registered_minis[mini.get("mini_id")] = mini
            
            for mini_id, script_path in sorted(minis.items()):
                script_name = script_path.name
                
                # Hubステータス
                if mini_id in registered_minis:
                    mini_info = registered_minis[mini_id]
                    hub_status_str = mini_info.get("status", "unknown")
                    # ポートを取得
                    endpoints = mini_info.get("endpoints", {})
                    health_url = endpoints.get("health", "")
                    port = None
                    if health_url:
                        try:
                            # http://127.0.0.1:8011/health からポートを抽出
                            import re
                            match = re.search(r':(\d+)/', health_url)
                            if match:
                                port = int(match.group(1))
                        except:
                            pass
                else:
                    hub_status_str = "not_registered"
                    port = None
                
                # ヘルスチェック
                is_healthy, health_msg = self.check_mini_health(mini_id, port)
                health_str = "[OK] healthy" if is_healthy else f"[ERROR] {health_msg[:12]}"
                
                # プロセス状態
                process_status = ""
                if mini_id in self.running_processes:
                    process = self.running_processes[mini_id]
                    if process.poll() is None:
                        process_status = f" (PID: {process.pid})"
                    else:
                        process_status = " (stopped)"
                
                print(f"{mini_id:<25} {script_name:<30} {hub_status_str:<15} {health_str:<15}{process_status}")
        
        print("-" * 80)
        print()
    
    def stop_mini(self, mini_id: str) -> bool:
        """
        Miniを停止（手動停止フラグを設定）
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        
        Returns
        -------
        bool
            成功した場合True
        """
        try:
            # manual_stopディレクトリを確保
            MANUAL_STOP_DIR.mkdir(parents=True, exist_ok=True)
            
            # 手動停止フラグを設定
            flag_file = MANUAL_STOP_DIR / f"{mini_id}.flag"
            flag_file.touch()
            
            print(f"[STOP] Manual stop flag set for Mini '{mini_id}'")
            print(f"[STOP] Note: To actually stop the process, use:")
            print(f"  taskkill /F /FI \"WINDOWTITLE eq *{mini_id}*\"")
            print(f"[STOP] To resume auto-recovery, delete: {flag_file}")
            
            return True
        
        except Exception as e:
            print(f"[ERROR] Failed to set stop flag for Mini '{mini_id}': {e}")
            return False
    
    def monitor(self, interval: int = 5):
        """
        モニタリングモード（自動再起動）
        
        Parameters
        ----------
        interval : int
            チェック間隔（秒）
        """
        # Hubが起動していることを確認（必要に応じて自動起動）
        if not self.ensure_hub_running():
            print(f"[WARN] Failed to ensure Hub is running, but continuing monitor mode")
        
        print("=" * 80)
        print("NoStall Mini Manager - Monitor Mode")
        print("=" * 80)
        print(f"Check interval: {interval} seconds")
        print("Press Ctrl+C to stop")
        print("=" * 80)
        print()
        
        try:
            while True:
                minis = self.discover_minis()
                hub_status = self.get_hub_status()
                
                # Hubに登録されているMiniのマップ
                registered_minis = {}
                if hub_status.get("status") == "ok":
                    for mini in hub_status.get("minis", []):
                        registered_minis[mini.get("mini_id")] = mini
                
                # 各Miniをチェック
                for mini_id in minis.keys():
                    # Hubに登録されていない場合
                    if mini_id not in registered_minis:
                        print(f"[WARN] [{time.strftime('%H:%M:%S')}] Mini '{mini_id}' not registered in Hub, starting...")
                        self.start_mini(mini_id)
                        time.sleep(2)
                        continue
                    
                    mini_info = registered_minis[mini_id]
                    status = mini_info.get("status", "unknown")
                    
                    # エラー状態またはunknownの場合
                    if status in ["error", "unknown"]:
                        print(f"[WARN] [{time.strftime('%H:%M:%S')}] Mini '{mini_id}' status is '{status}', restarting...")
                        
                        # 既存プロセスを停止
                        if mini_id in self.running_processes:
                            process = self.running_processes[mini_id]
                            if process.poll() is None:
                                try:
                                    process.terminate()
                                    process.wait(timeout=5)
                                except:
                                    process.kill()
                            del self.running_processes[mini_id]
                        
                        # 再起動
                        self.start_mini(mini_id)
                        time.sleep(2)
                
                # プロセス状態をチェック
                for mini_id, process in list(self.running_processes.items()):
                    if process.poll() is not None:  # プロセスが終了している
                        print(f"[WARN] [{time.strftime('%H:%M:%S')}] Mini '{mini_id}' process stopped, restarting...")
                        del self.running_processes[mini_id]
                        self.start_mini(mini_id)
                        time.sleep(2)
                
                time.sleep(interval)
        
        except KeyboardInterrupt:
            print()
            print()
            print("=" * 80)
            print("Monitor mode stopped by user")
            print("=" * 80)
            print()
            print(f"Running processes: {len(self.running_processes)}")
            print("Note: Mini processes will continue running in background")
            print("To stop all Minis, close the console windows or use:")
            print("  taskkill /F /FI \"WINDOWTITLE eq *uvicorn*\"")
            print()


def main():
    """メイン処理"""
    parser = argparse.ArgumentParser(
        description="NoStall Mini Manager - Miniノードの管理・監視ツール"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command")
    
    # status コマンド
    status_parser = subparsers.add_parser("status", help="Show Mini status")
    
    # start-all コマンド
    start_all_parser = subparsers.add_parser("start-all", help="Start all Minis")
    
    # start コマンド
    start_parser = subparsers.add_parser("start", help="Start a specific Mini")
    start_parser.add_argument("mini_id", help="Mini ID (e.g., mini_commit_001)")
    
    # stop コマンド
    stop_parser = subparsers.add_parser("stop", help="Stop a specific Mini (set manual stop flag)")
    stop_parser.add_argument("mini_id", help="Mini ID (e.g., mini_commit_001)")
    
    # monitor コマンド
    monitor_parser = subparsers.add_parser("monitor", help="Monitor mode (auto-restart)")
    monitor_parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Check interval in seconds (default: 5)"
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    manager = MiniManager()
    
    if args.command == "status":
        manager.show_status()
    
    elif args.command == "start-all":
        manager.start_all()
    
    elif args.command == "start":
        manager.start_mini(args.mini_id)
    
    elif args.command == "stop":
        manager.stop_mini(args.mini_id)
    
    elif args.command == "monitor":
        manager.monitor(args.interval)


if __name__ == "__main__":
    main()

