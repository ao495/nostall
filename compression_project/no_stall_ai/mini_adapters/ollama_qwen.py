"""
Qwen Coder Adapter

Qwen 2.5 Coder（1.5B / 7B） アダプタ。
コード生成・補完に最適化。
"""

from mini_adapters.base import BaseLLMAdapter
from typing import Optional
from pathlib import Path
import os

try:
    import requests
except ImportError:
    requests = None


class QwenAdapter(BaseLLMAdapter):
    """Qwen 2.5 Coder アダプタ"""
    
    def __init__(
        self,
        model: str = "qwen2.5-coder:1.5b-instruct",
        ollama_api_base: Optional[str] = None,
        cache_dir: Optional[Path] = None,
        **kwargs
    ):
        """
        Args:
            model: Qwen モデル名
            ollama_api_base: Ollama API base URL
            cache_dir: キャッシュディレクトリ
        """
        super().__init__(model=model, cache_dir=cache_dir, **kwargs)
        self.ollama_api_base = (
            ollama_api_base or os.environ.get("OLLAMA_API_BASE", 
            "http://localhost:11434/api")
        )

    def _call(self, prompt: str, mode: str = "auto", **kwargs) -> str:
        """
        Qwen で推論実行
        
        Args:
            prompt: プロンプト
            mode: 推論モード（code/write/analyze/auto）
            
        Returns:
            生成テキスト
        """
        if not requests:
            raise RuntimeError("requests library is required")
        
        # モード別パラメータ調整
        max_tokens = 512
        temperature = 0.7
        
        if mode == "code":
            max_tokens = 1024
            temperature = 0.1  # コード生成は低温度
        elif mode == "write":
            max_tokens = 2048
            temperature = 0.8
        elif mode == "analyze":
            max_tokens = 512
            temperature = 0.5
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "temperature": temperature,
            "top_p": 0.9,
            "max_tokens": max_tokens,
        }
        
        url = f"{self.ollama_api_base}/generate"
        response = requests.post(url, json=payload, timeout=self.timeout)
        response.raise_for_status()
        
        data = response.json()
        return data.get("response", "")
