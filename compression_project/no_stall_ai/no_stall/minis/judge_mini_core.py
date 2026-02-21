"""
judge_mini_core.py
Judge Mini Core - AI Judge層のコアロジック

複数のMiniの出力を評価し、スコアを返す。
"""

import json
import logging
from typing import Dict, Any, List, Optional

from ..llm_client import call_llm

logger = logging.getLogger("judge_mini.core")


class JudgeMiniCore:
    """
    Judge Miniのコアロジック
    
    複数のMiniの出力を評価し、スコアを返す。
    """
    
    def __init__(self, model: str = "gpt-4o-mini"):
        """
        初期化
        
        Parameters
        ----------
        model : str
            使用するLLMモデル名（デフォルト: "gpt-4o-mini"）
        """
        self.model = model
        self.logger = logger
        self.logger.info(f"JudgeMiniCore initialized: model={model}")
    
    def judge(
        self,
        text: str,
        operation: str,
        candidates: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        複数の候補を評価してスコアを返す
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        candidates : List[Dict[str, Any]]
            評価対象の候補リスト（mini_id, resultを含む）
        
        Returns
        -------
        Dict[str, Any]
            評価結果（scores: Dict[str, float] を含む）
        """
        if not candidates:
            return {
                "status": "error",
                "message": "No candidates provided",
            }
        
        # 各候補を評価
        scores = {}
        for candidate in candidates:
            mini_id = candidate.get("mini_id")
            result = candidate.get("result", "")
            
            if not mini_id:
                continue
            
            # LLMによる評価
            judge_score = self._evaluate_with_llm(text, operation, result)
            scores[mini_id] = judge_score
        
        return {
            "status": "ok",
            "scores": scores,
        }
    
    def _evaluate_with_llm(
        self,
        text: str,
        operation: str,
        result: str,
    ) -> float:
        """
        LLMを使って結果を評価
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        result : str
            評価対象の結果
        
        Returns
        -------
        float
            評価スコア（0.0-1.0）
        """
        # プロンプトを構築
        prompt = self._build_judge_prompt(text, operation, result)
        
        # LLMを呼び出す
        try:
            response = self._call_llm(prompt)
            score = self._parse_score(response)
            return score
        except Exception as e:
            self.logger.error(f"Failed to evaluate with LLM: {e}")
            # エラー時はデフォルトスコアを返す
            return 0.5
    
    def _build_judge_prompt(
        self,
        text: str,
        operation: str,
        result: str,
    ) -> str:
        """
        評価プロンプトを構築
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        result : str
            評価対象の結果
        
        Returns
        -------
        str
            プロンプト
        """
        prompt = f"""あなたはAI Judgeです。以下のタスクの結果を評価してください。

【タスク】
操作: {operation}
入力テキスト:
{text[:500]}

【結果】
{result[:1000]}

【評価基準】
- タスクの要求を満たしているか
- 出力の品質（正確性、適切性、完成度）
- 入力に対する適切な処理が行われているか

【出力形式】
スコアを0.0から1.0の間の数値で返してください。
JSON形式で返してください: {{"score": 0.85}}

評価スコア:"""
        return prompt
    
    def _call_llm(self, prompt: str) -> str:
        """
        LLMを呼び出す
        
        JudgeMini用のLLM呼び出し。
        - 決定論的に動くよう temperature=0.0
        - スコアの安定性が最優先
        
        Parameters
        ----------
        prompt : str
            プロンプト
        
        Returns
        -------
        str
            LLMの応答
        
        Raises
        ------
        Exception
            LLM呼び出しに失敗した場合（NoStall側がretryする）
        """
        try:
            return call_llm(
                prompt=prompt,
                model=self.model,
                temperature=0.0,  # 決定論的：スコアの安定性が最優先
            )
        except Exception as e:
            self.logger.error(f"LLM call failed in JudgeMini: {e}")
            raise
    
    def _parse_score(self, response: str) -> float:
        """
        LLMの応答からスコアを抽出
        
        Parameters
        ----------
        response : str
            LLMの応答
        
        Returns
        -------
        float
            スコア（0.0-1.0）
        """
        try:
            # JSON形式を試す
            if "{" in response and "}" in response:
                # JSON部分を抽出
                start = response.find("{")
                end = response.rfind("}") + 1
                json_str = response[start:end]
                data = json.loads(json_str)
                score = float(data.get("score", 0.5))
                return max(0.0, min(1.0, score))
            
            # 数値のみを抽出
            import re
            numbers = re.findall(r"0\.\d+|1\.0|\d+\.\d+", response)
            if numbers:
                score = float(numbers[0])
                return max(0.0, min(1.0, score))
            
            # デフォルトスコア
            return 0.5
        except Exception as e:
            self.logger.warning(f"Failed to parse score from response: {e}")
            return 0.5

