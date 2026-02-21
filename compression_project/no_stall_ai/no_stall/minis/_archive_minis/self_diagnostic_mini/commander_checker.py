"""
commander_checker.py
Commander API専用チェッカー（拡張用）
"""

import requests
from typing import Dict, Any

COMMANDER_URL = "http://127.0.0.1:8200"


def check_commander_health() -> Dict[str, Any]:
    """Commander APIのヘルスチェック"""
    try:
        r = requests.get(f"{COMMANDER_URL}/health", timeout=3)
        return {"ok": r.status_code == 200, "status_code": r.status_code}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def check_commander_minis() -> Dict[str, Any]:
    """Commander経由でMini一覧を取得"""
    try:
        r = requests.get(f"{COMMANDER_URL}/api/minis/list", timeout=3)
        return {"ok": r.status_code == 200, "data": r.json() if r.status_code == 200 else None}
    except Exception as e:
        return {"ok": False, "error": str(e)}

