"""
test_runner.py
統合テストランナー（拡張用）
"""

import subprocess
from typing import Dict, Any


def run_integration_test() -> Dict[str, Any]:
    """統合テストを実行"""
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


def parse_test_results(stdout: str) -> Dict[str, Any]:
    """テスト結果をパース"""
    # 簡単なパースロジック（必要に応じて拡張）
    lines = stdout.split("\n")
    passed = sum(1 for line in lines if "✅" in line or "PASS" in line)
    failed = sum(1 for line in lines if "❌" in line or "FAIL" in line)
    
    return {
        "passed": passed,
        "failed": failed,
        "total": passed + failed
    }

