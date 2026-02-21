"""
process_launcher.py
プロセス起動モジュール

Phase 5: Commander & Mini 起動
- uvicorn を順番に起動
- ログ監視つき
- Phase 3.5: Mini自動再起動対応
"""
import subprocess
import time
import signal
import sys
from pathlib import Path
from typing import Dict, Any, List, Optional
import platform
from .mini_restart_manager import MiniRestartManager


class ProcessLauncher:
    """プロセス起動器"""
    
    def __init__(self, port_map: Dict[str, int]):
        self.base_dir = Path(__file__).resolve().parents[2]
        self.port_map = port_map
        self.processes: List[subprocess.Popen] = []
        self.is_windows = platform.system() == "Windows"
        self.restart_manager = MiniRestartManager(port_map, self.base_dir)
        self.mini_processes: Dict[str, subprocess.Popen] = {}
    
    def launch_all(self):
        """すべてのプロセスを起動"""
        print("  Starting Commander...")
        self._launch_commander()
        
        # 少し待ってからMiniを起動
        time.sleep(2)
        
        print("  Starting Minis...")
        self._launch_minis()
        
        # Phase 3.5: Mini起動検証と自動再起動
        print("\n🔍 Phase 3.5: Verifying Mini startup...")
        self._verify_and_recover_minis()
        
        print("\n✅ All processes started")
        print("\n📊 Process status:")
        for i, proc in enumerate(self.processes):
            status = "running" if proc.poll() is None else f"exited ({proc.returncode})"
            print(f"   [{i+1}] {status}")
        
        # 再起動履歴を表示
        restart_summary = self.restart_manager.get_restart_summary()
        if restart_summary["total_restarts"] > 0:
            print(f"\n🔄 Auto-restart summary: {restart_summary['total_restarts']} Mini(s) recovered")
        
        print("\n💡 Press Ctrl+C to stop all processes")
        
        # シグナルハンドラを設定
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        # プロセスを監視（Ctrl+Cまで待機）
        try:
            while True:
                time.sleep(1)
                # プロセスが終了していないかチェック
                for i, proc in enumerate(self.processes):
                    if proc.poll() is not None:
                        print(f"\n⚠️  Process [{i+1}] exited unexpectedly (code: {proc.returncode})")
        except KeyboardInterrupt:
            print("\n🛑 Shutting down...")
            self._shutdown_all()
    
    def _launch_commander(self):
        """Commanderを起動"""
        commander_port = self.port_map.get("commander", 8200)
        
        cmd = [
            sys.executable,
            "-m", "uvicorn",
            "no_stall.commander:app",
            "--host", "127.0.0.1",
            "--port", str(commander_port),
            "--reload",
        ]
        
        try:
            creation_flags = 0
            if self.is_windows:
                # Windows: 非表示ウィンドウで起動
                creation_flags = subprocess.CREATE_NO_WINDOW
            
            proc = subprocess.Popen(
                cmd,
                cwd=self.base_dir,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
                text=True,
                creationflags=creation_flags
            )
            self.processes.append(proc)
            print(f"    ✓ Commander started on port {commander_port} (PID: {proc.pid})")
        except Exception as e:
            print(f"    ✗ Failed to start Commander: {e}")
            raise
    
    def _launch_minis(self):
        """すべてのMiniを起動"""
        # Mini起動スクリプトを使用（launch_all.py がある場合）
        # パス: no_stall_ai/no_stall/launch_all.py
        launch_script = self.base_dir / "no_stall" / "launch_all.py"
        
        if launch_script.exists():
            # launch_all.py を使用
            cmd = [sys.executable, str(launch_script)]
            try:
                creation_flags = 0
                if self.is_windows:
                    # Windows: 非表示ウィンドウで起動
                    creation_flags = subprocess.CREATE_NO_WINDOW
                
                proc = subprocess.Popen(
                    cmd,
                    cwd=self.base_dir,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.STDOUT,
                    text=True,
                    creationflags=creation_flags
                )
                self.processes.append(proc)
                self.mini_processes["launcher"] = proc
                print(f"    ✓ Minis launcher started (PID: {proc.pid})")
            except Exception as e:
                print(f"    ✗ Failed to start Minis launcher: {e}")
        else:
            print("    ⚠️  launch_all.py not found, skipping Mini launch")
            print("    💡 You can start Minis manually or create launch_all.py")
    
    def _verify_and_recover_minis(self):
        """Mini起動を検証し、失敗時は自動回復"""
        # 少し待ってから検証（起動時間を確保）
        time.sleep(3)
        
        # commander_config.jsonからMini情報を取得
        config_path = self.base_dir / "configs" / "commander_config.json"
        if not config_path.exists():
            print("    ⚠️  commander_config.json not found, skipping verification")
            return
        
        import json
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        # 各Miniを検証
        verified_count = 0
        failed_minis = []
        
        for mini_name, mini_config in config.items():
            if mini_name in ["Commander", "Hub"]:
                continue
            
            port = mini_config.get("port")
            task_port = mini_config.get("task_port", port)
            
            if port:
                print(f"    Checking {mini_name} (port {task_port})...", end=" ")
                success, error = self.restart_manager.verify_mini_startup(
                    mini_name, task_port, timeout=5
                )
                
                if success:
                    print("✓")
                    verified_count += 1
                else:
                    print(f"✗ ({error})")
                    failed_minis.append((mini_name, task_port, error))
        
        # 失敗したMiniを自動回復
        if failed_minis:
            print(f"\n    🔄 Attempting to recover {len(failed_minis)} failed Mini(s)...")
            for mini_name, port, error in failed_minis:
                new_port = self.restart_manager.handle_startup_failure(
                    mini_name, port, error
                )
                if new_port:
                    print(f"    ✅ {mini_name} recovered on port {new_port}")
                else:
                    print(f"    ❌ {mini_name} recovery failed")
        
        print(f"    ✓ Verified {verified_count} Mini(s) started successfully")
    
    def _signal_handler(self, signum, frame):
        """シグナルハンドラ"""
        print("\n🛑 Received shutdown signal")
        self._shutdown_all()
        sys.exit(0)
    
    def _shutdown_all(self):
        """すべてのプロセスを停止"""
        print("  Stopping all processes...")
        for i, proc in enumerate(self.processes):
            if proc.poll() is None:
                try:
                    if self.is_windows:
                        proc.terminate()
                    else:
                        proc.send_signal(signal.SIGTERM)
                    
                    # 5秒待ってから強制終了
                    try:
                        proc.wait(timeout=5)
                        print(f"    ✓ Process [{i+1}] stopped gracefully")
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        print(f"    ⚠️  Process [{i+1}] force killed")
                except Exception as e:
                    print(f"    ✗ Failed to stop process [{i+1}]: {e}")

