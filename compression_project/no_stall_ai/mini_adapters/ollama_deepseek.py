"""
DeepSeek Adapter

DeepSeek Coder（1.3B / 6.7B） アダプタ。
推論・分析に最適化。
"""

from mini_adapters.base import BaseLLMAdapter
from typing import Optional
from pathlib import Path
import os

try:
    import requests
except ImportError:
    requests = None


class DeepSeekAdapter(BaseLLMAdapter):
    """DeepSeek Coder アダプタ"""
    
    def __init__(
        self,
        model: str = "deepseek-coder:1.3b-instruct",
        ollama_api_base: Optional[str] = None,
        cache_dir: Optional[Path] = None,
        **kwargs
    ):
        """
        Args:
            model: DeepSeek モデル名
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
        DeepSeek で推論実行
        
        Args:
            prompt: プロンプト
            mode: 推論モード（code/write/analyze/auto）
            
        Returns:
            生成テキスト
        """
        if not requests:
            raise RuntimeError("requests library is required")
        
        # DeepSeek は推論・分析強化
        max_tokens = 512
        temperature = 0.5
        
        if mode == "code":
            max_tokens = 1280
            temperature = 0.2
        elif mode == "analyze":
            max_tokens = 768
            temperature = 0.3
        elif mode == "write":
            max_tokens = 1024
            temperature = 0.6
        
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
