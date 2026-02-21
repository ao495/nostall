"""
bootflow_mini.py
BootFlow Mini - NoStall OS の起動管理システム

5フェーズの起動プロセスを実行
"""
import json
import time
from pathlib import Path
from typing import Dict, Any

from .env_check import EnvChecker
from .port_allocator import PortAllocator
from .mini_validator import MiniValidator
from .process_launcher import ProcessLauncher


class BootFlowMini:
    """BootFlow Mini - 起動管理システム"""
    
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parents[2]
        self.config_path = self.base_dir / "no_stall" / "config" / "boot_runtime.json"
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
    
    def run(self):
        """
        起動プロセスを実行
        
        5フェーズ:
        1. 環境チェック
        2. ポート割り当て
        3. Mini構成チェック
        4. 認証（予約）
        5. プロセス起動
        """
        print("=" * 60)
        print("🚀 NoStall BootLoader starting...")
        print("=" * 60)
        print()
        
        try:
            # ============================
            # Phase 1: Env Check
            # ============================
            print("🔍 Phase 1: Environment Check...")
            env_result = EnvChecker().run()
            if env_result["status"] == "error":
                raise RuntimeError("Environment check failed")
            print()
            
            # ============================
            # Phase 2: Port Allocation
            # ============================
            print("🔌 Phase 2: Port Allocation...")
            port_allocator = PortAllocator()
            port_map = port_allocator.allocate_ports()
            
            # ポート設定を保存
            port_allocator.save_config()
            print()
            
            # ============================
            # Phase 3: Mini Validation
            # ============================
            print("📦 Phase 3: Mini Structure Check...")
            mini_result = MiniValidator().validate()
            if mini_result["status"] == "error":
                raise RuntimeError("Mini validation failed")
            print()
            
            # ============================
            # Phase 4: Authentication (reserved)
            # ============================
            print("🔐 Phase 4: Auth Check (skipped)")
            # LicenseMini().verify()  ← 後で追加
            print("    ✓ Authentication skipped (reserved for future)")
            print()
            
            # ============================
            # Phase 5: Start Commander & Minis
            # ============================
            print("🚀 Phase 5: Launching processes...")
            launcher = ProcessLauncher(port_map)
            
            # 起動情報を保存
            self._save_runtime(port_map)
            
            # プロセスを起動（ここでブロック）
            launcher.launch_all()
            
        except KeyboardInterrupt:
            print("\n\n🛑 Boot process interrupted by user")
            raise
        except Exception as e:
            print(f"\n\n❌ Boot process failed: {e}")
            raise
        finally:
            print("\n" + "=" * 60)
            print("🎉 NoStall Boot completed!")
            print("=" * 60)
    
    def _save_runtime(self, port_map: Dict[str, int]):
        """
        起動時のランタイム情報を保存
        
        Parameters
        ----------
        port_map : Dict[str, int]
            ポートマッピング
        """
        data = {
            "ports": port_map,
            "timestamp": time.time(),
            "boot_version": "1.0.0",
        }
        
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        print(f"  ✓ Runtime info saved to {self.config_path.relative_to(self.base_dir)}")




