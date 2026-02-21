"""
deepseek_worker_core.py
DeepSeek Worker Core - DeepSeekローカル推論を呼び出すコアクラス

DeepSeekローカル実行環境に合わせて実装を差し替えてください。
"""

import logging
import time
import requests
from typing import Dict, Any, Optional

logger = logging.getLogger("deepseek_worker.core")


class DeepSeekWorkerCore:
    """
    DeepSeek Worker Core
    
    DeepSeekローカル推論を呼び出すコアクラス。
    """
    
    def __init__(
        self,
        model_path: str = "models/deepseek",
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        timeout: int = 60,
    ):
        """
        初期化
        
        Parameters
        ----------
        model_path : str
            DeepSeekモデルのパスまたはエンドポイント（後方互換性のため保持）
        base_url : str, optional
            ローカルDeepSeek APIのベースURL（デフォルト: "http://127.0.0.1:11434/api/generate"）
        model_name : str, optional
            使用するモデル名（デフォルト: "deepseek"）
        max_tokens : int, optional
            最大トークン数（デフォルト: None、APIのデフォルト値を使用）
        temperature : float, optional
            温度パラメータ（デフォルト: None、APIのデフォルト値を使用）
        timeout : int
            HTTPリクエストのタイムアウト（秒）（デフォルト: 60）
        """
        self.model_path = model_path
        self.base_url = base_url or "http://127.0.0.1:11434/api/generate"
        self.model_name = model_name or "deepseek"
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout
        self.logger = logger
        self.logger.info(
            f"DeepSeekWorkerCore initialized: "
            f"base_url={self.base_url}, model_name={self.model_name}, "
            f"max_tokens={self.max_tokens}, temperature={self.temperature}, timeout={self.timeout}"
        )
    
    def run(self, text: str, operation: str) -> Dict[str, Any]:
        """
        タスクを実行
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名（summarize, rewrite, generate, fix など）
        
        Returns
        -------
        Dict[str, Any]
            実行結果（result, latency を含む）
        """
        start_time = time.time()
        
        try:
            # プロンプトを構築
            prompt = self._build_prompt(text, operation)
            
            # DeepSeekローカルを呼び出す
            result_text = self._run_local_llm(prompt)
            
            latency = time.time() - start_time
            
            return {
                "status": "ok",
                "result": result_text,
                "latency": latency,
                "operation": operation,
            }
        except Exception as e:
            self.logger.error(f"DeepSeek Worker execution failed: {e}")
            latency = time.time() - start_time
            return {
                "status": "error",
                "result": "",
                "latency": latency,
                "error": str(e),
            }
    
    def _build_prompt(self, text: str, operation: str) -> str:
        """
        プロンプトを構築
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        
        Returns
        -------
        str
            プロンプト
        """
        operation_prompts = {
            "summarize": "以下のテキストを要約してください。\n\n",
            "rewrite": "以下のテキストを書き直してください。\n\n",
            "generate": "以下の内容に基づいて生成してください。\n\n",
            "fix": "以下の内容を修正してください。\n\n",
            "markdown": "以下のテキストをMarkdown形式に整形してください。\n\n",
            "json": "以下のテキストをJSON形式に変換してください。\n\n",
            "code_fix": "以下のコードを修正してください。\n\n",
        }
        
        prompt_prefix = operation_prompts.get(operation, "以下のテキストを処理してください。\n\n")
        prompt = f"{prompt_prefix}{text}"
        
        return prompt
    
    def _run_local_llm(self, prompt: str) -> str:
        """
        ローカルDeepSeek APIを呼び出してテキスト生成を行う
        
        失敗時は例外を投げ、呼び出し側（Mini / NoStall）がリトライ可能にする。
        
        Parameters
        ----------
        prompt : str
            プロンプト
        
        Returns
        -------
        str
            LLMの応答テキスト
        
        Raises
        ------
        requests.exceptions.RequestException
            HTTPリクエストエラー
        RuntimeError
            想定外のレスポンスフォーマット
        Exception
            その他のエラー
        
        Note
        ----
        このメソッドは環境に合わせてレスポンスフォーマットの解析部分を調整してください。
        代表的なパターン：
        - Ollama: {"response": "..."}
        - OpenAI互換: {"choices": [{"message": {"content": "..."}}]}
        - vLLM: {"choices": [{"text": "..."}]}
        
        環境に合わせて調整が必要なポイント：
        1. base_url: ローカルDeepSeek APIのエンドポイントURL
        2. model_name: 使用するモデル名
        3. payloadの構造: API仕様に合わせて調整（例: "prompt" vs "messages"）
        4. レスポンス解析: 実際のAPIレスポンス形式に合わせて調整
        """
        url = self.base_url
        payload = {
            "model": self.model_name,
            "prompt": prompt,
        }
        
        # max_tokens と temperature が設定されている場合は追加
        if self.max_tokens is not None:
            payload["max_tokens"] = self.max_tokens
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        
        try:
            # HTTP POSTでローカルDeepSeek APIを呼び出す
            self.logger.debug(f"[DeepSeekWorkerCore] Calling local LLM: url={url}, model={self.model_name}")
            resp = requests.post(url, json=payload, timeout=self.timeout)
            resp.encoding = "utf-8"  # UTF-8エンコーディングを明示的に設定
            resp.raise_for_status()
            data = resp.json()
            
            # レスポンスフォーマットの解析
            # 環境に合わせて以下のいずれかのパターンに対応
            # ⚠️ ここは環境に合わせて調整ポイント ⚠️
            
            # パターン1: {"response": "..."} 形式（Ollama等）
            if "response" in data:
                response_text = data["response"]
                if response_text:
                    self.logger.debug(f"[DeepSeekWorkerCore] Received response (pattern 1): length={len(response_text)}")
                    return response_text
            
            # パターン2: {"choices": [...]} 形式（OpenAI互換 / vLLM等）
            if "choices" in data and data["choices"]:
                choice = data["choices"][0]
                if isinstance(choice, dict):
                    # OpenAI互換: {"message": {"content": "..."}}
                    if "message" in choice and isinstance(choice["message"], dict):
                        content = choice["message"].get("content", "")
                        if content:
                            self.logger.debug(f"[DeepSeekWorkerCore] Received response (pattern 2a - OpenAI): length={len(content)}")
                            return content
                    # vLLM等: {"text": "..."}
                    if "text" in choice:
                        text = choice["text"]
                        if text:
                            self.logger.debug(f"[DeepSeekWorkerCore] Received response (pattern 2b - vLLM): length={len(text)}")
                            return text
            
            # パターン3: 直接テキストが返る場合（非標準）
            if isinstance(data, str):
                self.logger.debug(f"[DeepSeekWorkerCore] Received response (pattern 3 - direct string): length={len(data)}")
                return data
            
            # パターン4: {"text": "..."} が直接ある場合（一部のAPI）
            if "text" in data:
                text = data["text"]
                if text:
                    self.logger.debug(f"[DeepSeekWorkerCore] Received response (pattern 4 - direct text): length={len(text)}")
                    return text
            
            # 想定外のフォーマット
            self.logger.error(f"[DeepSeekWorkerCore] Unexpected response format: {data}")
            raise RuntimeError(
                f"Unexpected DeepSeek response format: {data}. "
                f"Expected 'response' key or 'choices' array with 'message'/'text' keys, "
                f"or direct 'text' key. Please adjust the response parsing logic in "
                f"_run_local_llm() to match your local DeepSeek API format."
            )
            
        except requests.exceptions.Timeout:
            self.logger.error(f"[DeepSeekWorkerCore] Request timeout after {self.timeout}s: url={url}")
            raise
        except requests.exceptions.HTTPError as e:
            self.logger.error(f"[DeepSeekWorkerCore] HTTP error {e.response.status_code}: {e}")
            raise
        except requests.exceptions.RequestException as e:
            self.logger.error(f"[DeepSeekWorkerCore] HTTP request failed: {e}")
            raise
        except ValueError as e:
            # JSON解析エラー
            self.logger.error(f"[DeepSeekWorkerCore] JSON parse error: {e}")
            raise RuntimeError(f"Failed to parse response as JSON: {e}")
        except Exception as e:
            self.logger.exception(f"[DeepSeekWorkerCore] Local LLM call failed: {e}")
            raise

