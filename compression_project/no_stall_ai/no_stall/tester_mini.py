"""
tester_mini.py
TesterMini - 検証専門のミニ

Commanderにテスト指示を出し、結果を収集する
"""
from __future__ import annotations

import requests
import time
import logging
from typing import Dict, Any, List, Optional
from pathlib import Path

logger = logging.getLogger("tester_mini")


class TesterMini:
    """
    検証専門のミニ
    
    Commanderにテストケースを投げ、結果を収集する
    """
    
    def __init__(self, commander_url: str = "http://127.0.0.1:8200"):
        """
        Parameters
        ----------
        commander_url : str
            CommanderのURL
        """
        self.commander_url = commander_url
        self.test_results: List[Dict[str, Any]] = []
    
    def get_test_cases(self) -> List[Dict[str, Any]]:
        """
        テストケースを取得
        
        Returns
        -------
        List[Dict[str, Any]]
            テストケースのリスト
        """
        return [
            {
                "name": "create_mini_basic",
                "op": "generate",  # ZeroTokenRequestに必須
                "intent": "create_mini",
                "args": {
                    "name": "test_mini_ztv2",
                    "description": "Test mini for ZeroToken v2 verification"
                },
                "expected_status": "done",
            },
            {
                "name": "check_code_basic",
                "op": "check",  # ZeroTokenRequestに必須
                "intent": "check_code",
                "args": {
                    "target": "test_file.py",
                    "checks": ["syntax", "lint"]
                },
                "expected_status": "done",
            },
            {
                "name": "fix_error_basic",
                "op": "fix",  # ZeroTokenRequestに必須
                "intent": "fix_error",
                "args": {
                    "error_message": "SyntaxError: invalid syntax",
                    "file_path": "test.py"
                },
                "expected_status": "done",
            },
        ]
    
    def run_test_case(
        self,
        test_case: Dict[str, Any],
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        """
        テストケースを実行
        
        Parameters
        ----------
        test_case : Dict[str, Any]
            テストケース
        max_retries : int
            最大リトライ回数
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        test_name = test_case.get("name", "unknown")
        logger.info(f"[TesterMini] Running test: {test_name}")
        
        request_data = {
            "op": test_case.get("op", "clarify"),  # ZeroTokenRequestに必須
            "intent": test_case["intent"],
            "args": test_case.get("args", {}),
            "mode": "zero_token",  # デフォルト
        }
        
        start_time = time.time()
        result = None
        error = None
        
        for attempt in range(max_retries + 1):
            try:
                response = requests.post(
                    f"{self.commander_url}/zero_token/loop",
                    json=request_data,
                    timeout=120
                )
                response.raise_for_status()
                result = response.json()
                break
            except requests.exceptions.ConnectionError:
                error = f"Commanderに接続できません: {self.commander_url}"
                logger.error(f"[TesterMini] {error}")
                break
            except Exception as e:
                error = str(e)
                logger.warning(f"[TesterMini] Test {test_name} attempt {attempt+1} failed: {e}")
                if attempt < max_retries:
                    time.sleep(2)  # リトライ前に待機
        
        duration = time.time() - start_time
        
        test_result = {
            "test_name": test_name,
            "test_case": test_case,
            "success": result is not None and result.get("status") == "ok",
            "result": result,
            "error": error,
            "duration": duration,
            "attempts": attempt + 1 if error else 1,
        }
        
        # 期待されるステータスと比較
        if result:
            final_status = result.get("final_status", result.get("status", "unknown"))
            expected_status = test_case.get("expected_status", "done")
            test_result["status_match"] = final_status == expected_status
        
        self.test_results.append(test_result)
        return test_result
    
    def run_all_tests(
        self,
        test_cases: Optional[List[Dict[str, Any]]] = None,
        max_retries: int = 2,
    ) -> List[Dict[str, Any]]:
        """
        すべてのテストケースを実行
        
        Parameters
        ----------
        test_cases : Optional[List[Dict[str, Any]]]
            テストケースのリスト。Noneの場合はデフォルトを使用
        max_retries : int
            最大リトライ回数
        
        Returns
        -------
        List[Dict[str, Any]]
            テスト結果のリスト
        """
        if test_cases is None:
            test_cases = self.get_test_cases()
        
        results = []
        for test_case in test_cases:
            result = self.run_test_case(test_case, max_retries=max_retries)
            results.append(result)
            time.sleep(1)  # テスト間の待機
        
        return results
    
    def get_summary(self) -> Dict[str, Any]:
        """
        テスト結果のサマリーを取得
        
        Returns
        -------
        Dict[str, Any]
            サマリー
        """
        if not self.test_results:
            return {
                "total": 0,
                "success": 0,
                "failed": 0,
                "success_rate": 0.0,
                "avg_duration": 0.0,
            }
        
        total = len(self.test_results)
        success = sum(1 for r in self.test_results if r.get("success", False))
        failed = total - success
        success_rate = success / total if total > 0 else 0.0
        avg_duration = sum(r.get("duration", 0) for r in self.test_results) / total
        
        return {
            "total": total,
            "success": success,
            "failed": failed,
            "success_rate": success_rate,
            "avg_duration": avg_duration,
            "results": self.test_results,
        }

