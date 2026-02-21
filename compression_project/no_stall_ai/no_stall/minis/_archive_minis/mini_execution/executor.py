"""
executor.py
実行処理と再実行を担当するロジック
"""
from typing import Dict, Any, List, Optional
from .sandbox import SandboxExecutor
from .repairer import CodeRepairer


class CodeExecutor:
    """
    コード実行と自動修復を担当するクラス
    
    - まず sandbox を叩く
    - 失敗 → repairer に投げる
    - 修正版コードで再実行
    - 最大3回までループ
    - 全実行ログをまとめて返却
    """
    
    MAX_ATTEMPTS = 3  # 最大試行回数
    
    def __init__(self, timeout: float = 3.0):
        """
        Parameters
        ----------
        timeout : float
            実行タイムアウト（秒）
        """
        self.sandbox = SandboxExecutor(timeout=timeout)
        self.repairer = CodeRepairer()
    
    def execute_with_repair(
        self,
        language: str,
        code: str,
        max_attempts: int = MAX_ATTEMPTS
    ) -> Dict[str, Any]:
        """
        コードを実行し、エラーがあれば自動修復して再実行
        
        Parameters
        ----------
        language : str
            言語（"python" または "powershell"）
        code : str
            実行するコード
        max_attempts : int
            最大試行回数
            
        Returns
        -------
        Dict[str, Any]
            実行結果
            {
                "status": "ok" | "error",
                "success": bool,
                "attempts": List[Dict],
                "final_code": str,
                "final_result": Dict
            }
        """
        attempts: List[Dict[str, Any]] = []
        current_code = code
        
        for attempt_num in range(1, max_attempts + 1):
            # 実行
            result = self.sandbox.execute(language, current_code)
            
            # 試行結果を記録
            attempt_result = {
                "attempt": attempt_num,
                "code": current_code,
                "stdout": result.get("stdout", ""),
                "stderr": result.get("stderr", ""),
                "returncode": result.get("returncode", -1),
                "success": result.get("success", False),
                "error": result.get("error")
            }
            attempts.append(attempt_result)
            
            # 成功した場合は終了
            if result.get("success", False):
                return {
                    "status": "ok",
                    "success": True,
                    "attempts": attempts,
                    "final_code": current_code,
                    "final_result": result
                }
            
            # 最後の試行の場合は終了
            if attempt_num >= max_attempts:
                return {
                    "status": "ok",
                    "success": False,
                    "attempts": attempts,
                    "final_code": current_code,
                    "final_result": result
                }
            
            # 修復を試みる
            error_output = result.get("stderr", "") or result.get("stdout", "")
            repair_result = self.repairer.repair_code(
                language=language,
                original_code=current_code,
                error_output=error_output,
                stdout=result.get("stdout", ""),
                stderr=result.get("stderr", "")
            )
            
            # 修復後のコードを取得
            repaired_code = repair_result.get("repaired_code", current_code)
            
            # 修復できなかった場合は終了
            if repaired_code == current_code:
                return {
                    "status": "ok",
                    "success": False,
                    "attempts": attempts,
                    "final_code": current_code,
                    "final_result": result,
                    "repair_failed": True
                }
            
            # 修復後のコードで再試行
            current_code = repaired_code
        
        # ここには到達しないはずだが、念のため
        return {
            "status": "ok",
            "success": False,
            "attempts": attempts,
            "final_code": current_code,
            "final_result": result
        }







