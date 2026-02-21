"""
Adapter Selector

推論モードやハイントに基づいて
最適なアダプタを選択するロジック。
"""

from typing import Dict, Any, List, Optional, Type
from mini_adapters.base import BaseLLMAdapter
from mini_adapters.ollama_qwen import QwenAdapter
from mini_adapters.ollama_llama import LlamaAdapter
from mini_adapters.ollama_deepseek import DeepSeekAdapter


# モデルマップ
ADAPTER_REGISTRY: Dict[str, Type[BaseLLMAdapter]] = {
    "qwen": QwenAdapter,
    "qwen2.5-coder:1.5b-instruct": QwenAdapter,
    "qwen2.5-coder:7b-instruct": QwenAdapter,
    "llama": LlamaAdapter,
    "llama3.2:1b-instruct": LlamaAdapter,
    "llama3.2:8b-instruct": LlamaAdapter,
    "deepseek": DeepSeekAdapter,
    "deepseek-coder:1.3b-instruct": DeepSeekAdapter,
    "deepseek-coder:6.7b-instruct": DeepSeekAdapter,
}

# モード別推奨モデル
MODE_TO_PREFERRED_MODEL: Dict[str, str] = {
    "code": "qwen2.5-coder:1.5b-instruct",  # Qwen: コード生成最強
    "analyze": "deepseek-coder:1.3b-instruct",  # DeepSeek: 分析最強
    "write": "llama3.2:1b-instruct",  # Llama: バランス型
    "auto": "qwen2.5-coder:1.5b-instruct",  # デフォルト
}


def get_adapter(
    model: Optional[str] = None,
    mode: str = "auto",
    **kwargs
) -> BaseLLMAdapter:
    """
    推論モードとモデル名に基づいてアダプタを取得・初期化
    
    Args:
        model: モデル名（未指定時はモードから推奨）
        mode: 推論モード (code/analyze/write/auto)
        **kwargs: アダプタに渡すキーワード引数
        
    Returns:
        初期化されたアダプタインスタンス
    """
    # モデル選択ロジック
    if not model:
        model = MODE_TO_PREFERRED_MODEL.get(mode, "qwen2.5-coder:1.5b-instruct")
    
    # 短縮形のマッピング
    model_key = model.lower()
    if model_key not in ADAPTER_REGISTRY:
        # フルモデル名で探す
        for key, adapter_class in ADAPTER_REGISTRY.items():
            if model_key in key.lower():
                model_key = key
                break
        else:
            # 見つからない場合はデフォルト
            model = "qwen2.5-coder:1.5b-instruct"
            model_key = model
    
    adapter_class = ADAPTER_REGISTRY[model_key]
    return adapter_class(model=model, **kwargs)


def get_all_adapters(**kwargs) -> Dict[str, BaseLLMAdapter]:
    """
    全アダプタをインスタンス化
    （並列推論用）
    
    Returns:
        {model_name: adapter_instance}
    """
    adapters = {}
    seen = set()
    
    for model, adapter_class in ADAPTER_REGISTRY.items():
        # 短縮形は一度だけ処理
        if adapter_class in seen:
            continue
        seen.add(adapter_class)
        
        # どのモデルを使うか？（最初に見つかったもの）
        adapters[adapter_class.__name__] = adapter_class(**kwargs)
    
    return adapters


def get_adapter_by_name(name: str, **kwargs) -> BaseLLMAdapter:
    """
    アダプタクラス名で直接取得
    
    Args:
        name: アダプタクラス名 (QwenAdapter / LlamaAdapter / DeepSeekAdapter)
        
    Returns:
        初期化されたアダプタインスタンス
    """
    registry_by_class = {
        "QwenAdapter": QwenAdapter,
        "LlamaAdapter": LlamaAdapter,
        "DeepSeekAdapter": DeepSeekAdapter,
    }
    
    adapter_class = registry_by_class.get(name)
    if not adapter_class:
        raise ValueError(f"Unknown adapter: {name}")
    
    return adapter_class(**kwargs)


# ============================================================================
# 推奨デフォルト設定
# ============================================================================

DEFAULT_ADAPTER = "qwen2.5-coder:1.5b-instruct"

ADAPTER_PROFILES: Dict[str, Dict[str, Any]] = {
    "fast": {
        "model": "qwen2.5-coder:1.5b-instruct",
        "max_retries": 2,
        "timeout": 10,
    },
    "balanced": {
        "model": "qwen2.5-coder:1.5b-instruct",
        "max_retries": 3,
        "timeout": 30,
    },
    "stable": {
        "model": "llama3.2:1b-instruct",
        "max_retries": 5,
        "timeout": 60,
    },
    "deep": {
        "model": "deepseek-coder:1.3b-instruct",
        "max_retries": 3,
        "timeout": 30,
    },
}


def get_adapter_from_profile(
    profile: str = "balanced",
    **kwargs
) -> BaseLLMAdapter:
    """
    プロファイル名からアダプタを取得
    
    Args:
        profile: プロファイル名 (fast/balanced/stable/deep)
        
    Returns:
        初期化されたアダプタインスタンス
    """
    profile_config = ADAPTER_PROFILES.get(
        profile,
        ADAPTER_PROFILES["balanced"]
    )
    
    # ユーザーのキーワード引数でオーバーライド
    config = {**profile_config, **kwargs}
    model = config.pop("model")
    
    return get_adapter(model=model, **config)
