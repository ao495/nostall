"""人間用フィルタ""" 
from .rules_common import normalize_text

def filter_human(text: str) -> dict:
    from .rules_common import normalize_text
    normalized_text = normalize_text(text)
    # TODO: 基本保持＋軽い整形
    return {
        "id": None,
        "input": text,
        "compressed": normalized_text,
        "ratio": len(normalized_text) / len(text) if text else 0,
        "success": True
    }
