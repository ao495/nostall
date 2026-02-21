"""
mini_checker.py
個別Mini専用チェッカー（拡張用）
"""

import requests
from typing import Dict, Any, List


def check_mini_health(mini_id: str, port: int) -> Dict[str, Any]:
    """個別Miniのヘルスチェック"""
    try:
        health_url = f"http://127.0.0.1:{port}/health"
        r = requests.get(health_url, timeout=3)
        return {
            "mini_id": mini_id,
            "ok": r.status_code == 200,
            "status_code": r.status_code
        }
    except Exception as e:
        return {
            "mini_id": mini_id,
            "ok": False,
            "error": str(e)
        }


def check_all_minis(minis_info: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """全Miniのヘルスチェック"""
    results = {}
    for mini_id, info in minis_info.items():
        port = info.get("port") or info.get("task_port")
        if port:
            results[mini_id] = check_mini_health(mini_id, port)
        else:
            results[mini_id] = {"mini_id": mini_id, "ok": False, "error": "no port"}
    return results

