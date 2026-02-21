"""
fixer.py
自動修復ロジック（拡張用）
"""

import subprocess
from typing import Dict, Any, List


def suggest_fixes(diagnose_result: Dict[str, Any]) -> Dict[str, Any]:
    """診断結果に基づいて修復提案を生成"""
    fixes = {}
    
    # Hub 未応答
    if not diagnose_result.get("hub", {}).get("ok", False):
        fixes["hub"] = {
            "action": "restart",
            "command": "python -m uvicorn no_stall_ai.no_stall.hub_api:app --host 127.0.0.1 --port 8100 --reload"
        }
    
    # Commander 未応答
    if not diagnose_result.get("commander", {}).get("ok", False):
        fixes["commander"] = {
            "action": "restart",
            "command": "python -m uvicorn no_stall_ai.no_stall.commander:app --host 127.0.0.1 --port 8200 --reload"
        }
    
    # Mini 未応答
    minis = diagnose_result.get("minis", {})
    mini_fixes = {}
    for mini_id, info in minis.items():
        if not info.get("ok", False):
            mini_fixes[mini_id] = {
                "action": "restart",
                "command": f"python -m no_stall.scripts.start_upper_layer_minis --mini {mini_id.split('_')[0]}"
            }
    if mini_fixes:
        fixes["minis"] = mini_fixes
    
    # テスト失敗
    if not diagnose_result.get("tests", {}).get("ok", False):
        fixes["tests"] = {
            "action": "check_logs",
            "message": "Integration test failed. Check stdout/stderr for details."
        }
    
    return fixes


def execute_fix(fix_type: str, target: str = None) -> Dict[str, Any]:
    """修復を実行（実装は慎重に）"""
    # 注意: 自動実行は危険な場合があるため、提案のみ返す
    return {
        "status": "suggestion_only",
        "message": "Auto-fix execution is disabled for safety. Please execute fixes manually."
    }

