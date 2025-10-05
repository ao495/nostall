import re
from typing import Iterable, Tuple


def _apply_replacements(text: str, replacements: Iterable[Tuple[str, str]]) -> str:
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def _truncate_sentences(text: str, max_sentences: int = 2) -> str:
    parts = [segment for segment in text.split("\u3002") if segment]
    if len(parts) <= max_sentences:
        return text
    return "\u3002".join(parts[:max_sentences]) + "\u3002"


def compress_text(text: str) -> str:
    """Apply lightweight rules to shorten boilerplate while keeping meaning."""
    literal_replacements = [
        ("\u30fb", "-"),
        ("\u30b1\u30fc\u30b9", "Case"),
        ("\u306e\u305f\u3081\u306b", "\u3067"),
        ("\u3092\u62c5\u5f53", "\u62c5\u5f53"),
        ("\u95a2\u4fc2\u90e8\u7f72\u306f", "\u95a2\u4fc2\u90e8\u7f72:"),
        ("\u5fc5\u8981\u306a\u30c4\u30fc\u30eb\u306f", "\u30c4\u30fc\u30eb:"),
        ("\u60f3\u5b9a\u30ea\u30b9\u30af\u3068\u3057\u3066", "\u30ea\u30b9\u30af:"),
        ("\u9031\u6b21\u30df\u30fc\u30c6\u30a3\u30f3\u30b0", "\u9031\u6b21MTG"),
        ("\u30e6\u30fc\u30b6\u30fc\u30a4\u30f3\u30bf\u30d3\u30e5\u30fc", "\u30e6\u30fc\u30b6\u30fc\u8abf\u67fb"),
        ("\u9867\u5ba2\u5411\u3051", "\u9867\u5ba2\u5411"),
        ("KPI\u30ec\u30dd\u30fc\u30c8", "KPI\u30ec\u30dd"),
        ("Slack\u306e", "Slack"),
        ("Notion\u306e", "Notion"),
        ("\u30d0\u30c3\u30af\u30a2\u30c3\u30d7\u30d7\u30e9\u30f3\u3082\u7528\u610f\u3059\u308b", "\u30d0\u30c3\u30af\u30a2\u30c3\u30d7\u6e96\u5099"),
        ("\u627f\u8a8d\u30d5\u30ed\u30fc\u304c\u4e09\u6bb5\u968e\u3042\u308b", "\u627f\u8a8d\u30d5\u30ed\u30fc3\u6bb5\u968e"),
        ("\u30ec\u30d3\u30e5\u30fc\u671f\u9650\u306f", "\u30ec\u30d3\u30e5\u30fc\u671f\u9650:"),
        ("\u7de0\u5207\u306f", "\u7de0\u5207:"),
        ("\u9867\u5ba2\u5411\u544a\u77e5", "\u9867\u5ba2\u544a\u77e5"),
        ("\u30af\u30e9\u30a6\u30c9\u30b9\u30c8\u30ec\u30fc\u30b8\u306e\u6574\u7406\u3082\u4e26\u884c\u3057\u3066\u884c\u3046", "\u30af\u30e9\u30a6\u30c9\u6574\u7406\u3082\u4e26\u884c"),
        ("\u5916\u90e8\u30d1\u30fc\u30c8\u30ca\u30fc\u3068\u306e\u5951\u7d04\u66f8\u30c1\u30a7\u30c3\u30af\u304c\u6b8b\u3063\u3066\u3044\u308b", "\u5916\u90e8\u5951\u7d04\u30c1\u30a7\u30c3\u30af\u6b8b"),
    ]

    text = _apply_replacements(text, literal_replacements)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\u3002+", "\u3002", text)
    text = re.sub(r"\u3001+", "\u3001", text)
    text = _truncate_sentences(text)
    return text
