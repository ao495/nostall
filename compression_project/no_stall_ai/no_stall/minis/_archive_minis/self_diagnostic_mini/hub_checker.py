"""
hub_checker.py
Hub API専用チェッカー（拡張用）
"""

import requests
from typing import Dict, Any

HUB_URL = "http://127.0.0.1:8100"


def check_hub_health() -> Dict[str, Any]:
    """Hub APIのヘルスチェック"""
    try:
        r = requests.get(f"{HUB_URL}/api/minis/list", timeout=3)
        return {"ok": r.status_code == 200, "status_code": r.status_code}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def check_hub_elo_synergy() -> Dict[str, Any]:
    """Hub APIのELO/Synergy状態をチェック"""
    try:
        elo_resp = requests.get(f"{HUB_URL}/api/minis/elo", timeout=3)
        synergy_resp = requests.get(f"{HUB_URL}/api/minis/synergy", timeout=3)
        
        return {
            "elo": elo_resp.json() if elo_resp.status_code == 200 else None,
            "synergy": synergy_resp.json() if synergy_resp.status_code == 200 else None
        }
    except Exception as e:
        return {"error": str(e)}

