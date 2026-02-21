"""
MiniAdapters Package

ローカル LLM アダプタセット。
複数モデルの一元管理・選択。
"""

from mini_adapters.base import BaseLLMAdapter
from mini_adapters.ollama_qwen import QwenAdapter
from mini_adapters.ollama_llama import LlamaAdapter
from mini_adapters.ollama_deepseek import DeepSeekAdapter
from mini_adapters.adapter_selector import (
    get_adapter,
    get_adapter_by_name,
    get_all_adapters,
    get_adapter_from_profile,
    ADAPTER_REGISTRY,
    MODE_TO_PREFERRED_MODEL,
)

__all__ = [
    "BaseLLMAdapter",
    "QwenAdapter",
    "LlamaAdapter",
    "DeepSeekAdapter",
    "get_adapter",
    "get_adapter_by_name",
    "get_all_adapters",
    "get_adapter_from_profile",
    "ADAPTER_REGISTRY",
    "MODE_TO_PREFERRED_MODEL",
]
