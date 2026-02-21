"""
self_diagnostic_core.py
SelfDiagnosticMini のメインロジック
NoStall全体の自己診断＋自己修復コア
"""

import subprocess
import requests
import json
import time
from typing import Dict, Any, List

HUB_URL = "http://127.0.0.1:8100"
COMMANDER_URL = "http://127.0.0.1:8200"


class SelfDiagnosticCore:
    """NoStall全体の自己診断＋自己修復コア"""

    def __init__(self, logger):
        self.logger = logger

    # ===============================================================
    # DIAGNOSE
    # ===============================================================
    def diagnose_all(self) -> Dict[str, Any]:
        """全診断を実行"""
        result = {
            "hub": self.check_hub(),
            "commander": self.check_commander(),
            "minis": self.check_minis(),
            "tests": self.run_tests(),
            "hub_elo": self.check_hub_elo(),
            "hub_synergy": self.check_hub_synergy()
        }
        return result

    # ---------------- Hub チェック ----------------
    def check_hub(self) -> Dict[str, Any]:
        """Hub APIの状態をチェック"""
        try:
            r = requests.get(f"{HUB_URL}/api/minis/list", timeout=3)
            js = r.json()
            return {"ok": True, "data": js}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------------- Commander チェック ----------------
    def check_commander(self) -> Dict[str, Any]:
        """Commander APIの状態をチェック"""
        try:
            r = requests.get(f"{COMMANDER_URL}/api/minis/list", timeout=3)
            js = r.json()
            return {"ok": True, "data": js}
        except Exception as e:
            return {"ok": False, "error": str(e)}
    
    # ---------------- Hub ELO チェック ----------------
    def check_hub_elo(self) -> Dict[str, Any]:
        """Hub APIのELOレーティングを確認"""
        try:
            r = requests.get(f"{HUB_URL}/api/minis/elo", timeout=3)
            js = r.json()
            return {"ok": True, "data": js}
        except Exception as e:
            return {"ok": False, "error": str(e)}
    
    # ---------------- Hub Synergy チェック ----------------
    def check_hub_synergy(self) -> Dict[str, Any]:
        """Hub APIの相性マップを確認"""
        try:
            r = requests.get(f"{HUB_URL}/api/minis/synergy", timeout=3)
            js = r.json()
            return {"ok": True, "data": js}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------------- Mini チェック ----------------
    def check_minis(self) -> Dict[str, Any]:
        """Hubに登録されている全Miniのheartbeatを確認"""
        try:
            minis_resp = requests.get(f"{HUB_URL}/api/minis/list", timeout=3).json()
            minis = minis_resp.get("minis", {})

            results = {}

            for mini_id, info in minis.items():
                port = info.get("port") or info.get("task_port")
                if not port:
                    results[mini_id] = {"ok": False, "error": "no port"}
                    continue

                try:
                    # Miniのhealthエンドポイントをチェック
                    endpoints = info.get("endpoints", {})
                    health_url = endpoints.get("health") or f"http://127.0.0.1:{port}/health"
                    hb = requests.get(health_url, timeout=3)
                    results[mini_id] = {"ok": hb.status_code == 200, "port": port}
                except Exception as e:
                    results[mini_id] = {"ok": False, "error": str(e), "port": port}

            return results

        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ---------------- Python テスト実行 ----------------
    def run_tests(self) -> Dict[str, Any]:
        """統合テストを実行して結果を返す"""
        try:
            proc = subprocess.run(
                ["python", "-m", "no_stall.tests.test_upper_layer_minis_integration"],
                capture_output=True,
                text=True,
                timeout=60
            )
            return {
                "ok": proc.returncode == 0,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "returncode": proc.returncode
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "Test timeout"}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ===============================================================
    # FIX (自動修復)
    # ===============================================================
    def auto_fix(self, diag_result: Dict[str, Any]) -> Dict[str, Any]:
        """診断結果に基づいて自動修復を実行"""
        fixes = {}

        # Hub 未応答 → Hub再起動提案
        if not diag_result["hub"]["ok"]:
            fixes["hub"] = "Hub API not responding: restart needed"

        # Commander 未応答 → 再起動提案
        if not diag_result["commander"]["ok"]:
            fixes["commander"] = "Commander not responding: restart needed"

        # Mini 未応答 → 再起動
        mini_fix = {}
        minis = diag_result.get("minis", {})
        for mini_id, info in minis.items():
            if not info.get("ok", False):
                mini_fix[mini_id] = "restart"
        if mini_fix:
            fixes["minis"] = mini_fix

        # テスト失敗 → ログ解析まで任せる
        if not diag_result["tests"]["ok"]:
            fixes["tests"] = "integration test failed: check stdout"

        return fixes

