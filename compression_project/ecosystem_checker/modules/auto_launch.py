"""
auto_launch.py
サービス自動起動モジュール
"""
import subprocess
import os
import time
from pathlib import Path

# プロジェクトルートを取得
PROJECT_ROOT = Path(__file__).resolve().parents[2]

SCRIPTS = {
    "hub": "scripts/run_hub.ps1",
    "commander": "scripts/run_commander.ps1",
    "clarify": "scripts/run_mini_clarify_001.ps1",
    "projectmap": "scripts/run_project_map_mini.ps1",
}


def launch_all_services():
    """全サービスを自動起動"""
    print("=== Launching all required services ===")
    
    for name, script in SCRIPTS.items():
        script_path = PROJECT_ROOT / script
        
        if not script_path.exists():
            print(f"[WARN] Script not found: {script_path}")
            continue

        print(f"[START] Starting {name} via {script}")
        try:
            # PowerShellスクリプトをバックグラウンドで起動
            subprocess.Popen(
                ["powershell", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
                cwd=str(PROJECT_ROOT),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            time.sleep(0.5)  # 軽い間隔を置く
        except Exception as e:
            print(f"[ERROR] Failed to start {name}: {e}")
    
    print("[OK] All services launched (checking ports next...)")

