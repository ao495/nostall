"""
cluster_status.py
クラスタの状態を表示するモジュール
"""
from __future__ import annotations
import socket
from typing import Dict
import requests

from .mini_scanner import load_cache


def is_port_open(port: int) -> bool:
    """ポートが開いているか確認"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def get_hub_minis() -> Dict:
    """HubからMini一覧を取得"""
    try:
        r = requests.get("http://127.0.0.1:8100/api/minis/list", timeout=2)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return {}


def print_status() -> None:
    """クラスタの状態を表示"""
    minis = load_cache()
    
    print("=== Cluster Scripts (from cache) ===")
    for m in minis:
        print(f"- {m.role:10s} {m.id:20s} script={m.script}")

    print("\n=== Ports ===")
    ports = {
        "hub": 8100,
        "clarify": 8101,
        "commander": 8200,
        "shadow_commander": 8202,
        "projectmap": 8302,
        "log_curator": 8306,
        "health": 8307,
        "test_runner": 8308,
    }
    
    for name, port in ports.items():
        status = "OPEN" if is_port_open(port) else "CLOSED"
        print(f"- {name:10s} {port}: {status}")

    print("\n=== Hub minis registry ===")
    hub_info = get_hub_minis()
    if not hub_info:
        print("hub not responding or /api/minis/list unavailable")
        return

    print(f"status={hub_info.get('status')} count={hub_info.get('count')}")
    minis_dict = hub_info.get("minis") or {}
    for mini_id, meta in minis_dict.items():
        role = meta.get("role", "?")
        depth = meta.get("depth", "?")
        alive = meta.get("status", "?")
        print(f"- {mini_id:20s} role={role:10s} depth={depth} alive={alive}")

