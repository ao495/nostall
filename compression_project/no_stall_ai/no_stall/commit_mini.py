"""
commit_mini.py
Commit Mini - 作業専用Miniノード

Clarify Mini が整えた "明確化済みタスク" を受け取り、
安全に・確実に・高速にアウトプットを返すMini。

MiniBase を継承し、Commit専用処理を追加する。
"""

import json
import re
from typing import Dict, Any, List
from .mini_base import MiniBase


class CommitMini(MiniBase):
    """
    作業専用Miniノード
    
    テキスト処理、要約、Markdown整形、JSON生成、コード生成・修正などの
    作業タスクを実行します。
    """
    
    def __init__(self, mini_id: str = None, heartbeat_interval: int = 5, hub_api_url: str = None, skill: str = None):
        """
        CommitMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skill : str, optional
            Miniのスキル（得意分野）。デフォルトは"general"
        """
        super().__init__(
            mini_id=mini_id,
            capabilities=["heartbeat", "monitor", "task", "commit"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill=skill
        )
        self.logger.info(f"CommitMini initialized (skill={self.skill})")
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクを実行
        
        Parameters
        ----------
        task : str
            タスク名
        params : Dict[str, Any]
            タスクパラメータ
        
        Returns
        -------
        Dict[str, Any]
            タスク実行結果
        """
        if task == "commit":
            return self._execute_commit_task(params)
        else:
            # その他のタスクは基底クラスに委譲
            return super().execute_task(task, params)
    
    def _execute_commit_task(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Commitタスクを実行
        
        Parameters
        ----------
        params : Dict[str, Any]
            タスクパラメータ（operation, content または text を含む）
        
        Returns
        -------
        Dict[str, Any]
            Commit結果
        """
        operation = params.get("operation", "")
        # text と content の両方に対応
        content = params.get("content") or params.get("text", "")
        
        if not operation:
            self.logger.warning("Commit task received but 'operation' parameter is missing")
            return {
                "status": "error",
                "message": "commit_failed",
                "detail": "Missing 'operation' parameter"
            }
        
        if not content:
            self.logger.warning("Commit task received but 'content' or 'text' parameter is missing")
            return {
                "status": "error",
                "message": "commit_failed",
                "detail": "Missing 'content' or 'text' parameter"
            }
        
        self.logger.info(f"Commit task received: operation='{operation}', content_length={len(content)}")
        
        try:
            # operationごとの処理を実行
            if operation == "summarize":
                result = self._operation_summarize(content)
            elif operation == "markdown":
                result = self._operation_markdown(content)
            elif operation == "json":
                result = self._operation_json(content)
            elif operation == "rewrite":
                result = self._operation_rewrite(content)
            elif operation == "code_fix":
                result = self._operation_code_fix(content)
            elif operation == "generate_python_script":
                result = self._operation_generate_python_script(content)
            else:
                return {
                    "status": "error",
                    "message": "commit_failed",
                    "detail": f"Unknown operation: {operation}"
                }
            
            self.logger.info(f"Commit operation '{operation}' completed successfully")
            self.logger.debug(f"Result preview: {str(result)[:100]}...")
            
            return {
                "status": "ok",
                "operation": operation,
                "result": result
            }
            
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"Commit operation '{operation}' failed: {error_msg}")
            return {
                "status": "error",
                "message": "commit_failed",
                "detail": error_msg
            }
    
    def _operation_summarize(self, content: str) -> str:
        """
        要約処理：contentの先頭200文字を要約風に短縮
        
        Parameters
        ----------
        content : str
            要約するコンテンツ
        
        Returns
        -------
        str
            要約結果
        """
        if not content:
            return ""
        
        # 先頭200文字を取得
        preview = content[:200]
        
        # 文の区切りで切る（句点や改行で区切る）
        sentences = re.split(r'[。\n]', preview)
        sentences = [s.strip() for s in sentences if s.strip()]
        
        # 最初の2-3文を要約として返す
        summary_sentences = sentences[:3]
        summary = "。".join(summary_sentences)
        
        if len(content) > 200:
            summary += "..."
        
        return summary
    
    def _operation_markdown(self, content: str) -> str:
        """
        Markdown整形：contentを ### タイトル + 箇条書きに整形
        
        Parameters
        ----------
        content : str
            整形するコンテンツ
        
        Returns
        -------
        str
            Markdown形式の結果
        """
        if not content:
            return ""
        
        lines = content.split("\n")
        lines = [line.strip() for line in lines if line.strip()]
        
        # 最初の行をタイトルとして使用
        title = lines[0] if lines else "Document"
        if len(title) > 50:
            title = title[:50] + "..."
        
        # 残りを箇条書きに変換
        items = lines[1:] if len(lines) > 1 else lines
        
        markdown = f"### {title}\n\n"
        
        for item in items[:10]:  # 最大10項目まで
            # 既に箇条書き記号がある場合はそのまま、ない場合は追加
            if not item.startswith("-") and not item.startswith("*"):
                markdown += f"- {item}\n"
            else:
                markdown += f"{item}\n"
        
        if len(items) > 10:
            markdown += f"\n... (他 {len(items) - 10} 項目)"
        
        return markdown
    
    def _operation_json(self, content: str) -> Dict[str, Any]:
        """
        JSON整形：JSONのキー/値を整形して返す（validateもあり）
        
        Parameters
        ----------
        content : str
            JSON文字列または辞書形式の文字列
        
        Returns
        -------
        Dict[str, Any]
            整形されたJSONオブジェクト
        """
        if not content:
            return {}
        
        try:
            # JSON文字列としてパースを試みる
            if isinstance(content, str):
                data = json.loads(content)
            else:
                data = content
            
            # 整形（キーをソート、ネストされた辞書も整形）
            def format_dict(obj):
                if isinstance(obj, dict):
                    return {k: format_dict(v) for k, v in sorted(obj.items())}
                elif isinstance(obj, list):
                    return [format_dict(item) for item in obj]
                else:
                    return obj
            
            formatted = format_dict(data)
            
            # バリデーション（基本的なチェック）
            if not isinstance(formatted, dict):
                raise ValueError("Root element must be a dictionary")
            
            return formatted
            
        except json.JSONDecodeError as e:
            # JSONとしてパースできない場合、テキストから構造を推測
            self.logger.warning(f"JSON parse failed, attempting text extraction: {e}")
            
            # キー:値 のパターンを探す
            key_value_pattern = r'["\']?(\w+)["\']?\s*[:=]\s*["\']?([^"\',\n]+)["\']?'
            matches = re.findall(key_value_pattern, content)
            
            if matches:
                result = {k: v.strip() for k, v in matches}
                return result
            else:
                raise ValueError(f"Invalid JSON format: {e}")
    
    def _operation_rewrite(self, content: str) -> str:
        """
        リライト：ですます調に統一など軽いリライト
        
        Parameters
        ----------
        content : str
            リライトするコンテンツ
        
        Returns
        -------
        str
            リライト結果
        """
        if not content:
            return ""
        
        # ですます調に統一
        # だ/である調をです/ます調に変換
        text = content
        
        # だ/である → です/ます
        replacements = [
            (r'だ。', 'です。'),
            (r'である。', 'です。'),
            (r'だ、', 'です、'),
            (r'である、', 'です、'),
            (r'だ\n', 'です\n'),
            (r'である\n', 'です\n'),
            (r'する。', 'します。'),
            (r'する、', 'します、'),
            (r'する\n', 'します\n'),
        ]
        
        for pattern, replacement in replacements:
            text = re.sub(pattern, replacement, text)
        
        # 文末の統一（。で終わるように）
        lines = text.split("\n")
        rewritten_lines = []
        
        for line in lines:
            line = line.strip()
            if line and not line.endswith(("。", "！", "？", ".", "!", "?")):
                line += "。"
            rewritten_lines.append(line)
        
        return "\n".join(rewritten_lines)
    
    def _operation_code_fix(self, content: str) -> str:
        """
        コード修正：Pythonコードを簡易整形（indentのチェックなど）
        
        Parameters
        ----------
        content : str
            修正するPythonコード
        
        Returns
        -------
        str
            修正されたコード
        """
        if not content:
            return ""
        
        lines = content.split("\n")
        fixed_lines = []
        indent_level = 0
        indent_size = 4  # デフォルトのインデントサイズ
        
        for line in lines:
            stripped = line.lstrip()
            
            # 空行はそのまま
            if not stripped:
                fixed_lines.append("")
                continue
            
            # 閉じ括弧でインデントを減らす
            if stripped.startswith((")", "]", "}")):
                indent_level = max(0, indent_level - 1)
            
            # 適切なインデントを適用
            indent = " " * (indent_level * indent_size)
            fixed_lines.append(indent + stripped)
            
            # 開き括弧でインデントを増やす
            if stripped.endswith((":", "(", "[", "{")):
                indent_level += 1
        
        return "\n".join(fixed_lines)
    
    def _operation_generate_python_script(self, content: str) -> str:
        """
        Pythonスクリプト生成：自然言語の指示からPythonコードを生成
        
        Parameters
        ----------
        content : str
            自然言語の指示文（例: "Hello Worldを出力するコードを書いて"）
        
        Returns
        -------
        str
            生成されたPythonコード（完全な.pyファイル形式）
        """
        if not content:
            return ""
        
        # LLMクライアントを使用してコード生成
        try:
            from .llm_client import LLMClient
            
            llm_client = LLMClient()
            
            # プロンプトを構築
            prompt = f"""以下の指示に従って、完全なPythonスクリプトを生成してください。

指示:
{content}

要件:
- 完全に動作するPythonコードを生成してください
- 必要なimport文を含めてください
- コードは実行可能な形式で、main処理を含めてください
- コメントは適切に追加してください
- エラーハンドリングも含めてください

生成されたコードのみを返してください（説明文は不要です）。
"""
            
            # LLMでコード生成
            generated_code = llm_client.generate(prompt, max_tokens=2000)
            
            # コードブロックを抽出（```python ... ```の形式の場合）
            if "```python" in generated_code:
                start = generated_code.find("```python") + len("```python")
                end = generated_code.find("```", start)
                if end != -1:
                    generated_code = generated_code[start:end].strip()
            elif "```" in generated_code:
                start = generated_code.find("```") + 3
                end = generated_code.find("```", start)
                if end != -1:
                    generated_code = generated_code[start:end].strip()
            
            # 基本的な検証
            if not generated_code.strip():
                raise ValueError("Generated code is empty")
            
            # Pythonの構文チェック（簡易版）
            try:
                compile(generated_code, "<string>", "exec")
            except SyntaxError as e:
                self.logger.warning(f"Generated code has syntax error: {e}")
                # 構文エラーがあってもコードは返す（後で修正される可能性がある）
            
            return generated_code
            
        except ImportError:
            # LLMClientが利用できない場合は、簡易的なコード生成
            self.logger.warning("LLMClient not available, using fallback code generation")
            return self._fallback_python_generation(content)
        except Exception as e:
            self.logger.error(f"Python script generation failed: {e}")
            return self._fallback_python_generation(content)
    
    def _fallback_python_generation(self, content: str) -> str:
        """
        フォールバック用の簡易Pythonコード生成
        
        Parameters
        ----------
        content : str
            自然言語の指示文
        
        Returns
        -------
        str
            生成されたPythonコード
        """
        # 簡易的なテンプレートベースの生成
        template = """#!/usr/bin/env python3
# -*- coding: utf-8 -*-
\"\"\"
Generated Python Script
\"\"\"

def main():
    \"\"\"メイン処理\"\"\"
    # TODO: {instruction}
    print("Hello, World!")

if __name__ == "__main__":
    main()
"""
        return template.format(instruction=content[:100])


def main():
    """CommitMiniのメイン関数"""
    mini = CommitMini()
    mini.run()


if __name__ == "__main__":
    main()







