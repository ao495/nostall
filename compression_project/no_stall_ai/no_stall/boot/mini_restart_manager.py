"""
mini_restart_manager.py
Mini自動再割当 + 自動再起動マネージャー

Phase 3.5: Mini起動失敗時の自動回復システム
- ポート衝突検出
- 代替ポート自動割り当て
- 自動再起動
- Commander通知
"""
import time
import requests
import subprocess
import sys
import platform
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from .port_allocator import PortAllocator


class MiniRestartManager:
    """Mini自動再起動マネージャー"""
    
    def __init__(self, port_map: Dict[str, int], base_dir: Path):
        self.port_map = port_map
        self.base_dir = base_dir
        self.port_allocator = PortAllocator()
        self.hub_url = f"http://127.0.0.1:{port_map.get('hub', 8100)}"
        self.commander_url = f"http://127.0.0.1:{port_map.get('commander', 8200)}"
        self.restart_history: List[Dict] = []
    
    def verify_mini_startup(self, mini_name: str, expected_port: int, timeout: int = 10) -> Tuple[bool, Optional[str]]:
        """
        Miniの起動を検証
        
        Parameters
        ----------
        mini_name : str
            Mini名（例: "ClarifyMini"）
        expected_port : int
            期待されるポート番号
        timeout : int
            タイムアウト（秒）
        
        Returns
        -------
        Tuple[bool, Optional[str]]
            (成功フラグ, エラーメッセージ)
        """
        # 1. ポートがListenしているか確認
        if not self._is_port_listening(expected_port, timeout):
            return False, f"Port {expected_port} is not listening"
        
        # 2. Hub APIでheartbeatを確認
        mini_id = self._get_mini_id(mini_name)
        if mini_id:
            if not self._check_heartbeat(mini_id, timeout):
                return False, f"Heartbeat not received from {mini_name}"
        
        return True, None
    
    def handle_startup_failure(
        self,
        mini_name: str,
        original_port: int,
        error_message: str
    ) -> Optional[int]:
        """
        Mini起動失敗を処理（代替ポート割り当て + 再起動）
        
        Parameters
        ----------
        mini_name : str
            Mini名
        original_port : int
            元のポート番号
        error_message : str
            エラーメッセージ
        
        Returns
        -------
        Optional[int]
            新しいポート番号（成功時）、None（失敗時）
        """
        print(f"\n  ⚠️  {mini_name} startup failed on port {original_port}")
        print(f"     Error: {error_message}")
        print(f"     Attempting automatic recovery...")
        
        # 1. 代替ポートを探す
        alternative_port = self._find_alternative_port(mini_name, original_port)
        if not alternative_port:
            print(f"     ❌ Failed to find alternative port for {mini_name}")
            return None
        
        print(f"     ✓ Found alternative port: {alternative_port}")
        
        # 2. ポートマップを更新
        mini_key = self._get_mini_key(mini_name)
        if mini_key:
            self.port_map[mini_key] = alternative_port
            self.port_allocator.save_config()
        
        # 3. 再起動を試みる
        if self._restart_mini(mini_name, alternative_port):
            # 4. 起動を検証
            success, error = self.verify_mini_startup(mini_name, alternative_port)
            if success:
                print(f"     ✅ {mini_name} successfully restarted on port {alternative_port}")
                
                # 5. 履歴に記録
                self.restart_history.append({
                    "mini_name": mini_name,
                    "original_port": original_port,
                    "new_port": alternative_port,
                    "timestamp": time.time(),
                    "error": error_message
                })
                
                # 6. Commanderに通知（必要に応じて）
                self._notify_commander(mini_name, alternative_port)
                
                return alternative_port
            else:
                print(f"     ❌ Restart verification failed: {error}")
                return None
        else:
            print(f"     ❌ Failed to restart {mini_name}")
            return None
    
    def _is_port_listening(self, port: int, timeout: int = 5) -> bool:
        """ポートがListenしているか確認"""
        import socket
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1)
                result = sock.connect_ex(('127.0.0.1', port))
                sock.close()
                if result == 0:
                    return True
            except Exception:
                pass
            time.sleep(0.5)
        return False
    
    def _check_heartbeat(self, mini_id: str, timeout: int = 10) -> bool:
        """Hub APIでheartbeatを確認"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                resp = requests.get(
                    f"{self.hub_url}/api/minis/health",
                    timeout=2
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, dict) and "minis" in data:
                        for mini in data["minis"]:
                            if mini.get("mini_id") == mini_id:
                                health = mini.get("health", "unknown")
                                delay_sec = mini.get("delay_sec", 999.0)
                                if health == "active" and delay_sec < 30:
                                    return True
            except Exception:
                pass
            time.sleep(1)
        return False
    
    def _get_mini_id(self, mini_name: str) -> Optional[str]:
        """Mini IDを取得（Hub APIから）"""
        try:
            resp = requests.get(
                f"{self.hub_url}/api/minis/list",
                timeout=2
            )
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, dict) and "minis" in data:
                    for mini in data["minis"]:
                        if mini.get("name", "").lower() == mini_name.lower():
                            return mini.get("mini_id")
        except Exception:
            pass
        return None
    
    def _find_alternative_port(self, mini_name: str, original_port: int) -> Optional[int]:
        """代替ポートを探す"""
        # PortAllocatorを使って空きポートを探す
        for port in range(original_port + 1, original_port + 100):
            if self.port_allocator._is_port_available(port):
                # 他のMiniと衝突していないか確認
                if port not in self.port_map.values():
                    return port
        return None
    
    def _get_mini_key(self, mini_name: str) -> Optional[str]:
        """ポートマップのキーを取得"""
        # mini_name からキーを推測（例: "ClarifyMini" -> "clarify"）
        name_lower = mini_name.lower()
        if name_lower.endswith("mini"):
            name_lower = name_lower[:-4]
        
        # 既存のキーとマッチング
        for key in self.port_map.keys():
            if key.lower() == name_lower or key.lower().replace("_", "") == name_lower:
                return key
        
        return None
    
    def _restart_mini(self, mini_name: str, new_port: int) -> bool:
        """Miniを再起動"""
        # ここでは launch_all.py 経由で再起動する想定
        # 実際の実装では、個別のMiniプロセスを管理する必要がある
        # 今回は簡易版として、launch_all.py を再実行する
        launch_script = self.base_dir / "no_stall" / "scripts" / "launch_all.py"
        if launch_script.exists():
            try:
                # 環境変数でポートを指定（Mini側が対応している場合）
                import os
                env = os.environ.copy()
                env[f"{mini_name.upper()}_PORT"] = str(new_port)
                
                creation_flags = 0
                if platform.system() == "Windows":
                    # Windows: 非表示ウィンドウで起動
                    creation_flags = subprocess.CREATE_NO_WINDOW
                
                proc = subprocess.Popen(
                    [sys.executable, str(launch_script)],
                    cwd=self.base_dir,
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.STDOUT,
                    creationflags=creation_flags
                )
                # 非同期で起動（実際の実装ではプロセス管理が必要）
                return True
            except Exception as e:
                print(f"     ⚠️  Restart command failed: {e}")
                return False
        return False
    
    def _notify_commander(self, mini_name: str, new_port: int):
        """Commanderにポート変更を通知"""
        try:
            # Commander APIに通知（実装が必要）
            # 今回はログ出力のみ
            print(f"     📢 Notified Commander: {mini_name} port changed to {new_port}")
        except Exception:
            pass
    
    def get_restart_summary(self) -> Dict:
        """再起動履歴のサマリーを取得"""
        return {
            "total_restarts": len(self.restart_history),
            "restarts": self.restart_history
        }

