# launchpad.py

import json
import time
import sys
import argparse
from pathlib import Path

# 相対インポートと絶対インポートの両方に対応
try:
    from .process_utils import is_port_free, kill_port, run_powershell
    from .health_checker import wait_until_healthy
except ImportError:
    # 直接実行時は絶対インポート（orchestrator/ディレクトリから実行される場合）
    import sys
    from pathlib import Path
    orchestrator_dir = Path(__file__).resolve().parent
    if str(orchestrator_dir) not in sys.path:
        sys.path.insert(0, str(orchestrator_dir))
    from process_utils import is_port_free, kill_port, run_powershell
    from health_checker import wait_until_healthy


class MiniOrchestrator:
    def __init__(self, config_path="orchestrator/minis_config.json"):
        # プロジェクトルートを基準にパスを解決
        project_root = Path(__file__).resolve().parent.parent
        config_full_path = project_root / config_path
        
        with open(config_full_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)
        
        self.project_root = project_root

    # -----------------------------
    # 一括起動
    # -----------------------------
    def start_all(self):
        print("\n================================================")
        print("🚀 Starting NoStall Mini Network (Ultimate Mode)")
        print("================================================\n")

        for name, mini in self.config.items():
            self.start_single(name, mini)

    # -----------------------------
    # 個別起動
    # -----------------------------
    def start_single(self, name, mini):
        port = mini["port"]
        script = mini["script"]
        deps = mini.get("depends_on", [])

        print(f"\n💠 Starting [{name}] (port {port})")

        # 1. 依存するMiniを先に待つ
        for dep in deps:
            print(f"   ⏳ Waiting for dependency: {dep}")
            wait_until_healthy(self.config[dep]["port"])

        # 2. ポートが塞がってたら殺す
        if not is_port_free(port):
            print(f"   ⚠ Port {port} is in use. Killing...")
            kill_port(port)
            time.sleep(1)

        # 3. 起動（スクリプトパスをプロジェクトルート基準に解決）
        script_full_path = self.project_root / script
        if not script_full_path.exists():
            print(f"   ❌ Script not found: {script_full_path}")
            return
        
        print(f"   ▶ Launching script: {script}")
        run_powershell(str(script_full_path))
        time.sleep(1)

        # 4. ヘルスチェック
        if wait_until_healthy(port):
            print(f"   ✅ [{name}] is running!")
        else:
            print(f"   ❌ [{name}] FAILED to start.")

    # -----------------------------
    # 一括停止（ポートごと全ミニKill）
    # -----------------------------
    def stop_all(self):
        print("\n🛑 Stopping all Minis...")
        for name, mini in self.config.items():
            port = mini["port"]
            print(f"   Killing {name} (port {port})...")
            kill_port(port)
        print("🛑 All Minis stopped.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NoStall Mini Orchestrator")
    parser.add_argument(
        "--stop",
        action="store_true",
        help="Stop all running Minis"
    )
    parser.add_argument(
        "--config",
        default="orchestrator/minis_config.json",
        help="Path to minis config JSON file"
    )
    
    args = parser.parse_args()
    
    orchestrator = MiniOrchestrator(config_path=args.config)
    
    if args.stop:
        orchestrator.stop_all()
    else:
        orchestrator.start_all()

