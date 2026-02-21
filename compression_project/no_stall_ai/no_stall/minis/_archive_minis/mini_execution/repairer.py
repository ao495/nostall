"""
repairer.py
エラー修復ロジック - LLMを使ってコードを自動修復
"""
import sys
from pathlib import Path
from typing import Dict, Any, Optional
import json

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # mini_execution/ -> minis/ -> no_stall/ -> no_stall_ai/ -> compression_project/
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


class CodeRepairer:
    """
    コードエラー修復クラス
    
    LLMを使ってエラーを解析し、修正版コードを生成する
    """
    
    def __init__(self):
        """初期化"""
        # TODO: LLMクライアントの初期化（必要に応じて実装）
        pass
    
    def repair_code(
        self,
        language: str,
        original_code: str,
        error_output: str,
        stdout: str = "",
        stderr: str = ""
    ) -> Dict[str, Any]:
        """
        コードを修復
        
        Parameters
        ----------
        language : str
            言語（"python" または "powershell"）
        original_code : str
            元のコード
        error_output : str
            エラー出力
        stdout : str
            標準出力（あれば）
        stderr : str
            標準エラー出力（あれば）
            
        Returns
        -------
        Dict[str, Any]
            修復結果
            {
                "repaired_code": str,
                "diff": str,
                "explanation": str,
                "success": bool
            }
        """
        # エラー情報をまとめる
        error_info = {
            "language": language,
            "original_code": original_code,
            "error_output": error_output,
            "stdout": stdout,
            "stderr": stderr
        }
        
        # TODO: LLMを使ってコードを修復
        # 現時点では簡易的な修復ロジックを実装
        
        repaired_code = self._simple_repair(language, original_code, error_output)
        
        # 差分を計算
        diff = self._calculate_diff(original_code, repaired_code)
        
        return {
            "repaired_code": repaired_code,
            "diff": diff,
            "explanation": f"Code repaired based on error: {error_output[:100]}",
            "success": repaired_code != original_code
        }
    
    def _simple_repair(self, language: str, code: str, error: str) -> str:
        """
        簡易的なコード修復（LLM統合前のフォールバック）
        
        Parameters
        ----------
        language : str
            言語
        code : str
            元のコード
        error : str
            エラー出力
            
        Returns
        -------
        str
            修復後のコード（修復できない場合は元のコードを返す）
        """
        # 簡易的な修復ロジック
        # TODO: LLM統合後に置き換え
        
        # Pythonの一般的なエラーを修復
        if language.lower() == "python":
            # ZeroDivisionErrorの簡易修復例
            if "ZeroDivisionError" in error and "/0" in code:
                # 0除算を1に置き換え（例）
                repaired = code.replace("/0", "/1")
                if repaired != code:
                    return repaired
        
        # PowerShellの一般的なエラーを修復
        elif language.lower() in ("powershell", "ps", "pwsh"):
            # 一般的な構文エラーの簡易修復
            if "syntax error" in error.lower():
                # 簡易的な修復（実際にはLLMが必要）
                pass
        
        # 修復できない場合は元のコードを返す
        return code
    
    def _calculate_diff(self, original: str, repaired: str) -> str:
        """
        コードの差分を計算
        
        Parameters
        ----------
        original : str
            元のコード
        repaired : str
            修復後のコード
            
        Returns
        -------
        str
            差分文字列（unified diff形式）
        """
        if original == repaired:
            return ""
        
        # 簡易的な差分計算
        original_lines = original.splitlines()
        repaired_lines = repaired.splitlines()
        
        diff_lines = []
        diff_lines.append("--- original")
        diff_lines.append("+++ repaired")
        
        # 行ごとの差分を計算（簡易版）
        max_len = max(len(original_lines), len(repaired_lines))
        for i in range(max_len):
            orig_line = original_lines[i] if i < len(original_lines) else ""
            rep_line = repaired_lines[i] if i < len(repaired_lines) else ""
            
            if orig_line != rep_line:
                if orig_line:
                    diff_lines.append(f"- {orig_line}")
                if rep_line:
                    diff_lines.append(f"+ {rep_line}")
        
        return "\n".join(diff_lines)
    
    def repair_with_llm(
        self,
        language: str,
        original_code: str,
        error_output: str,
        stdout: str = "",
        stderr: str = ""
    ) -> Dict[str, Any]:
        """
        LLMを使ってコードを修復（将来実装）
        
        Parameters
        ----------
        language : str
            言語
        original_code : str
            元のコード
        error_output : str
            エラー出力
        stdout : str
            標準出力
        stderr : str
            標準エラー出力
            
        Returns
        -------
        Dict[str, Any]
            修復結果
        """
        # TODO: LLM統合
        # プロンプト例:
        # """
        # 以下の{language}コードをエラーログから修正して、実行可能な形にして返してください。
        # 
        # 元のコード:
        # {original_code}
        # 
        # エラー出力:
        # {error_output}
        # 
        # 標準出力:
        # {stdout}
        # 
        # 標準エラー:
        # {stderr}
        # 
        # 修正後のコードのみを返してください。
        # """
        
        # 現時点では簡易修復を使用
        return self.repair_code(language, original_code, error_output, stdout, stderr)







