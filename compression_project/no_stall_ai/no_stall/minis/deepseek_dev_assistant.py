"""
deepseek_dev_assistant.py
DeepSeek開発アシスタント - 開発環境に統合されたAIアシスタント

DeepSeek 8bを開発パートナーとして活用するための統合インターフェース
- コードレビュー
- コード提案
- バグ修正提案
- ドキュメント生成
- テスト生成
"""

import os
import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from .deepseek_worker_core import DeepSeekWorkerCore

logger = logging.getLogger("deepseek.dev_assistant")


class DeepSeekDevAssistant:
    """
    DeepSeek開発アシスタント
    
    DeepSeek 8bを開発パートナーとして活用するための統合クラス
    """
    
    def __init__(
        self,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        timeout: int = 120,
    ):
        """
        初期化
        
        Parameters
        ----------
        base_url : str, optional
            ローカルDeepSeek APIのベースURL
        model_name : str, optional
            使用するモデル名（デフォルト: "deepseek-chat"）
        max_tokens : int, optional
            最大トークン数
        temperature : float, optional
            温度パラメータ
        timeout : int
            HTTPリクエストのタイムアウト（秒）
        """
        self.worker_core = DeepSeekWorkerCore(
            model_path="deepseek-dev",
            base_url=base_url,
            model_name=model_name or "deepseek-chat",
            max_tokens=max_tokens,
            temperature=temperature or 0.7,
            timeout=timeout,
        )
        self.logger = logger
        self.logger.info("DeepSeekDevAssistant initialized")
    
    def review_code(
        self,
        code: str,
        file_path: Optional[str] = None,
        context: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        コードレビューを実行
        
        Parameters
        ----------
        code : str
            レビュー対象のコード
        file_path : str, optional
            ファイルパス（コンテキスト用）
        context : str, optional
            追加のコンテキスト情報
        
        Returns
        -------
        Dict[str, Any]
            レビュー結果（suggestions, issues, score を含む）
        """
        prompt = self._build_review_prompt(code, file_path, context)
        
        try:
            result = self.worker_core.run(prompt, "code_review")
            
            # 結果をパース
            review_result = self._parse_review_result(result.get("result", ""))
            
            return {
                "status": "ok",
                "suggestions": review_result.get("suggestions", []),
                "issues": review_result.get("issues", []),
                "score": review_result.get("score", 0.0),
                "summary": review_result.get("summary", ""),
                "latency": result.get("latency", 0),
            }
        except Exception as e:
            self.logger.error(f"Code review failed: {e}")
            return {
                "status": "error",
                "error": str(e),
            }
    
    def suggest_improvements(
        self,
        code: str,
        focus: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        コード改善提案を生成
        
        Parameters
        ----------
        code : str
            改善対象のコード
        focus : str, optional
            焦点（performance, readability, security など）
        
        Returns
        -------
        Dict[str, Any]
            改善提案（suggestions, improved_code を含む）
        """
        prompt = self._build_improvement_prompt(code, focus)
        
        try:
            result = self.worker_core.run(prompt, "code_fix")
            
            return {
                "status": "ok",
                "suggestions": self._extract_suggestions(result.get("result", "")),
                "improved_code": self._extract_code(result.get("result", "")),
                "latency": result.get("latency", 0),
            }
        except Exception as e:
            self.logger.error(f"Improvement suggestion failed: {e}")
            return {
                "status": "error",
                "error": str(e),
            }
    
    def fix_bug(
        self,
        code: str,
        error_message: Optional[str] = None,
        test_case: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        バグ修正提案を生成
        
        Parameters
        ----------
        code : str
            バグがあるコード
        error_message : str, optional
            エラーメッセージ
        test_case : str, optional
            テストケース
        
        Returns
        -------
        Dict[str, Any]
            修正提案（fixed_code, explanation を含む）
        """
        prompt = self._build_bug_fix_prompt(code, error_message, test_case)
        
        try:
            result = self.worker_core.run(prompt, "fix")
            
            return {
                "status": "ok",
                "fixed_code": self._extract_code(result.get("result", "")),
                "explanation": self._extract_explanation(result.get("result", "")),
                "latency": result.get("latency", 0),
            }
        except Exception as e:
            self.logger.error(f"Bug fix failed: {e}")
            return {
                "status": "error",
                "error": str(e),
            }
    
    def generate_documentation(
        self,
        code: str,
        doc_type: str = "docstring",
    ) -> Dict[str, Any]:
        """
        ドキュメントを生成
        
        Parameters
        ----------
        code : str
            ドキュメント化対象のコード
        doc_type : str
            ドキュメントタイプ（docstring, readme, api_doc など）
        
        Returns
        -------
        Dict[str, Any]
            生成されたドキュメント（documentation を含む）
        """
        prompt = self._build_doc_prompt(code, doc_type)
        
        try:
            result = self.worker_core.run(prompt, "generate")
            
            return {
                "status": "ok",
                "documentation": result.get("result", ""),
                "doc_type": doc_type,
                "latency": result.get("latency", 0),
            }
        except Exception as e:
            self.logger.error(f"Documentation generation failed: {e}")
            return {
                "status": "error",
                "error": str(e),
            }
    
    def generate_tests(
        self,
        code: str,
        test_framework: str = "pytest",
    ) -> Dict[str, Any]:
        """
        テストコードを生成
        
        Parameters
        ----------
        code : str
            テスト対象のコード
        test_framework : str
            テストフレームワーク（pytest, unittest など）
        
        Returns
        -------
        Dict[str, Any]
            生成されたテストコード（test_code を含む）
        """
        prompt = self._build_test_prompt(code, test_framework)
        
        try:
            result = self.worker_core.run(prompt, "generate")
            
            return {
                "status": "ok",
                "test_code": self._extract_code(result.get("result", "")),
                "test_framework": test_framework,
                "latency": result.get("latency", 0),
            }
        except Exception as e:
            self.logger.error(f"Test generation failed: {e}")
            return {
                "status": "error",
                "error": str(e),
            }
    
    def chat(
        self,
        message: str,
        context: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """
        開発に関する質問に回答
        
        Parameters
        ----------
        message : str
            質問メッセージ
        context : List[Dict[str, str]], optional
            会話履歴（[{"role": "user", "content": "..."}, ...]）
        
        Returns
        -------
        Dict[str, Any]
            回答（response を含む）
        """
        prompt = self._build_chat_prompt(message, context)
        
        try:
            result = self.worker_core.run(prompt, "generate")
            
            return {
                "status": "ok",
                "response": result.get("result", ""),
                "latency": result.get("latency", 0),
            }
        except Exception as e:
            self.logger.error(f"Chat failed: {e}")
            return {
                "status": "error",
                "error": str(e),
            }
    
    # プライベートメソッド
    
    def _build_review_prompt(self, code: str, file_path: Optional[str], context: Optional[str]) -> str:
        """コードレビュープロンプトを構築"""
        prompt = f"""以下のコードをレビューしてください。

ファイルパス: {file_path or "不明"}

{context or ""}

コード:
```python
{code}
```

以下の観点でレビューしてください：
1. バグや潜在的な問題
2. コードの品質（可読性、保守性）
3. パフォーマンスの改善点
4. ベストプラクティスへの準拠
5. セキュリティ上の懸念

レビュー結果を以下のJSON形式で返してください：
{{
    "summary": "総合的な評価",
    "score": 0.0-1.0のスコア,
    "issues": [
        {{"type": "bug|warning|suggestion", "line": 行番号, "message": "メッセージ"}}
    ],
    "suggestions": [
        {{"type": "improvement", "message": "改善提案"}}
    ]
}}
"""
        return prompt
    
    def _build_improvement_prompt(self, code: str, focus: Optional[str]) -> str:
        """改善提案プロンプトを構築"""
        focus_text = f"特に{focus}に焦点を当てて" if focus else ""
        prompt = f"""以下のコードを改善してください。{focus_text}

元のコード:
```python
{code}
```

改善されたコードと改善点の説明を提供してください。
"""
        return prompt
    
    def _build_bug_fix_prompt(self, code: str, error_message: Optional[str], test_case: Optional[str]) -> str:
        """バグ修正プロンプトを構築"""
        prompt = f"""以下のコードにバグがあります。修正してください。

コード:
```python
{code}
```

{f"エラーメッセージ: {error_message}" if error_message else ""}
{f"テストケース: {test_case}" if test_case else ""}

修正されたコードと修正内容の説明を提供してください。
"""
        return prompt
    
    def _build_doc_prompt(self, code: str, doc_type: str) -> str:
        """ドキュメント生成プロンプトを構築"""
        doc_type_map = {
            "docstring": "関数やクラスのdocstring",
            "readme": "README.md形式のドキュメント",
            "api_doc": "APIドキュメント",
        }
        doc_type_desc = doc_type_map.get(doc_type, doc_type)
        
        prompt = f"""以下のコードの{doc_type_desc}を生成してください。

コード:
```python
{code}
```

適切な{doc_type_desc}を生成してください。
"""
        return prompt
    
    def _build_test_prompt(self, code: str, test_framework: str) -> str:
        """テスト生成プロンプトを構築"""
        prompt = f"""以下のコードの{test_framework}テストコードを生成してください。

コード:
```python
{code}
```

包括的なテストコードを生成してください。
"""
        return prompt
    
    def _build_chat_prompt(self, message: str, context: Optional[List[Dict[str, str]]]) -> str:
        """チャットプロンプトを構築"""
        prompt = "あなたは開発アシスタントです。以下の質問に回答してください。\n\n"
        
        if context:
            prompt += "会話履歴:\n"
            for msg in context[-5:]:  # 最新5件のみ
                role = msg.get("role", "user")
                content = msg.get("content", "")
                prompt += f"{role}: {content}\n"
            prompt += "\n"
        
        prompt += f"質問: {message}\n\n回答:"
        return prompt
    
    def _parse_review_result(self, text: str) -> Dict[str, Any]:
        """レビュー結果をパース"""
        try:
            # JSON形式を探す
            import re
            json_match = re.search(r'\{.*\}', text, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
        except:
            pass
        
        # JSON形式でない場合はテキストから抽出
        return {
            "summary": text[:200],
            "score": 0.5,
            "issues": [],
            "suggestions": [{"type": "improvement", "message": text}],
        }
    
    def _extract_suggestions(self, text: str) -> List[str]:
        """改善提案を抽出"""
        suggestions = []
        lines = text.split("\n")
        for line in lines:
            if line.strip().startswith("-") or line.strip().startswith("*"):
                suggestions.append(line.strip())
        return suggestions if suggestions else [text]
    
    def _extract_code(self, text: str) -> str:
        """コードブロックを抽出"""
        import re
        code_match = re.search(r'```(?:python)?\n(.*?)\n```', text, re.DOTALL)
        if code_match:
            return code_match.group(1)
        return text
    
    def _extract_explanation(self, text: str) -> str:
        """説明を抽出"""
        import re
        # コードブロックを除去
        text_without_code = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
        return text_without_code.strip()












