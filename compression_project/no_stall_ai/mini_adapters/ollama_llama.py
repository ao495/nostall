"""
Llama Adapter

Meta Llama 3.2（1B / 8B） アダプタ。
安定性・バランス型推論。
"""

from mini_adapters.base import BaseLLMAdapter
from typing import Optional
from pathlib import Path
import os

try:
    import requests
except ImportError:
    requests = None


class LlamaAdapter(BaseLLMAdapter):
    """Llama 3.2 アダプタ"""
    
    def __init__(
        self,
        model: str = "llama3.2:1b-instruct",
        ollama_api_base: Optional[str] = None,
        cache_dir: Optional[Path] = None,
        **kwargs
    ):
        """
        Args:
            model: Llama モデル名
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
        Llama で推論実行
        
        Args:
            prompt: プロンプト
            mode: 推論モード（code/write/analyze/auto）
            
        Returns:
            生成テキスト
        """
        if not requests:
            raise RuntimeError("requests library is required")
        
        # Llama は安定性重視
        max_tokens = 512
        temperature = 0.6
        
        if mode == "code":
            max_tokens = 1024
            temperature = 0.3
        elif mode == "write":
            max_tokens = 1500
            temperature = 0.7
        elif mode == "analyze":
            max_tokens = 512
            temperature = 0.4
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "temperature": temperature,
            "top_p": 0.85,
            "max_tokens": max_tokens,
        }
        
        url = f"{self.ollama_api_base}/generate"
        response = requests.post(url, json=payload, timeout=self.timeout)
        response.raise_for_status()
        
        data = response.json()
        return data.get("response", "")
