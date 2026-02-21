# cluster_manager/cluster_launcher.py
from __future__ import annotations
import subprocess
import time
from pathlib import Path
from typing import List

from .mini_scanner import MiniInfo, scan_and_cache, load_cache

ROOT_DIR = Path(__file__).resolve().parents[1]


def launch_one(mini: MiniInfo) -> None:
    script_path = ROOT_DIR / mini.script
    if not script_path.exists():
        print(f"[launcher] script not found: {script_path}")
        return

    print(f"[launcher] starting {mini.role} ({mini.id}) via {script_path}")
    # PowerShellでバックグラウンド起動
    subprocess.Popen(
        [
            "powershell",
            "-ExecutionPolicy", "Bypass",
            "-File", str(script_path),
        ],
        cwd=str(ROOT_DIR),
    )
    # 少し間隔を空けて次へ
    time.sleep(0.5)


def launch_all(force_rescan: bool = False) -> List[MiniInfo]:
    if force_rescan:
        minis = scan_and_cache()
    else:
        minis = load_cache() or scan_and_cache()

    print("[launcher] launch order:")
    for m in minis:
        print(f"  - {m.priority:02d}: {m.role:10s} {m.id:20s} {m.script}")

    # 優先度順に起動
    for mini in minis:
        launch_one(mini)

    return minis

