"""
auto_coding_core.py
AutoCoding Core - コード差分パッチ生成のコアロジック

LLMを使ってコードの差分パッチ（UNIFIED DIFF形式）を生成する。
"""

import logging
import time
from typing import Dict, Any, Optional

from ..llm_client import call_llm

logger = logging.getLogger("auto_coding.core")


class AutoCodingCore:
    """
    AutoCoding Core
    
    コード差分パッチ（UNIFIED DIFF形式）を生成するコアクラス。
    """
    
    def __init__(self, model: str = "gpt-4o-mini"):
        """
        初期化
        
        Parameters
        ----------
        model : str
            使用するLLMモデル名
        """
        self.model = model
        self.logger = logger
        self.logger.info(f"AutoCodingCore initialized: model={model}")
    
    def generate_diff(
        self,
        base_files: Dict[str, str],
        instructions: str,
    ) -> str:
        """
        コード差分パッチを生成
        
        Parameters
        ----------
        base_files : Dict[str, str]
            ファイルパス -> ファイル内容のマッピング
        instructions : str
            変更指示
        
        Returns
        -------
        str
            UNIFIED DIFF形式のパッチ
        """
        try:
            # プロンプトを構築
            prompt = self._build_diff_prompt(base_files, instructions)
            
            # LLMを呼び出してdiffを生成
            diff_text = self._call_llm_for_diff(prompt)
            
            # diff形式を検証・整形
            diff = self._validate_and_format_diff(diff_text, base_files)
            
            return diff
        except Exception as e:
            self.logger.error(f"Failed to generate diff: {e}")
            raise
    
    def _build_diff_prompt(
        self,
        base_files: Dict[str, str],
        instructions: str,
    ) -> str:
        """
        差分生成用プロンプトを構築
        
        Parameters
        ----------
        base_files : Dict[str, str]
            ファイルパス -> ファイル内容のマッピング
        instructions : str
            変更指示
        
        Returns
        -------
        str
            プロンプト
        """
        prompt = f"""あなたはコード差分パッチ生成AIです。
以下のファイルに対して、指示に従ってUNIFIED DIFF形式のパッチを生成してください。

【変更指示】
{instructions}

【対象ファイル】
"""
        
        for file_path, content in base_files.items():
            prompt += f"\n--- ファイル: {file_path} ---\n"
            prompt += f"{content}\n"
        
        prompt += """
【出力形式】
UNIFIED DIFF形式で出力してください。例：

--- a/path/to/file.py
+++ b/path/to/file.py
@@ -10,7 +10,7 @@
 old_line
+new_line
 old_line2
-old_line3
+new_line3

【注意事項】
- 変更が必要ないファイルは含めないでください
- 正確な行番号を使用してください
- コンテキスト行（@@ の前後）を含めてください
- 複数ファイルの場合は、各ファイルごとに--- a/... と +++ b/... で区切ってください

パッチ:"""
        
        return prompt
    
    def _call_llm_for_diff(self, prompt: str) -> str:
        """
        LLMを呼び出してdiffを生成
        
        AutoCodingMini用のLLM呼び出し。
        - diff生成に特化
        - 形式はUNIFIED DIFFを厳守
        - temperature=0.1で安定生成
        
        Parameters
        ----------
        prompt : str
            プロンプト
        
        Returns
        -------
        str
            LLMの応答（diffテキスト）
        
        Raises
        ------
        Exception
            LLM呼び出しに失敗した場合（NoStall側がretryする）
        """
        try:
            return call_llm(
                prompt=prompt,
                model=self.model or "gpt-4o-mini",
                temperature=0.1,  # 安定性と創造性のバランス
            )
        except Exception as e:
            self.logger.error(f"LLM call failed in AutoCodingCore: {e}")
            raise
    
    def _validate_and_format_diff(
        self,
        diff_text: str,
        base_files: Dict[str, str],
    ) -> str:
        """
        diffテキストを検証・整形
        
        Parameters
        ----------
        diff_text : str
            生成されたdiffテキスト
        base_files : Dict[str, str]
            元のファイル内容
        
        Returns
        -------
        str
            整形されたdiffテキスト
        """
        # diffテキストからコードブロックを抽出
        if "```" in diff_text:
            # Markdownコードブロックから抽出
            lines = diff_text.split("\n")
            in_code_block = False
            diff_lines = []
            
            for line in lines:
                if line.strip().startswith("```"):
                    in_code_block = not in_code_block
                    continue
                if in_code_block:
                    diff_lines.append(line)
            
            if diff_lines:
                diff_text = "\n".join(diff_lines)
        
        # 基本的な検証
        if not diff_text.strip():
            raise ValueError("Generated diff is empty")
        
        # UNIFIED DIFF形式の基本チェック
        if not diff_text.startswith("---"):
            # 最初の---を探す
            lines = diff_text.split("\n")
            for i, line in enumerate(lines):
                if line.startswith("---"):
                    diff_text = "\n".join(lines[i:])
                    break
        
        return diff_text.strip()

