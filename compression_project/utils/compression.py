import re
from collections import Counter
from typing import List

STOP_WORDS = [
    "そして",
    "しかし",
    "それで",
    "なお",
    "ちなみに",
    "また",
]

LITERAL_RULES = [
    ("関係部署は", "関係部署:"),
    ("提案", "提案:"),
    ("課題", "課題:"),
    ("TODO", "TODO:"),
    ("リスク", "リスク:"),
    ("必要なツールは", "ツール:"),
    ("レビュー期限は", "レビュー期限:"),
    ("締切は", "締切:"),
    ("想定リスクとして", "リスク:"),
    ("プロジェクト", "PJ"),
    ("バックアップ", "BkUp"),
    ("ミーティング", "MTG"),
    ("データベース", "DB"),
    ("サーバー", "Srv"),
    ("レプリカ", "Replica"),
    ("フェイルオーバー", "FO"),
    ("クラウドストレージの整理も並行して行う", "クラウド整理も並行"),
    ("外部パートナーとの契約書チェックが残っている", "外部契約チェック残"),
    ("KPIレポート", "KPIレポ"),
]


_NUMBER_PATTERN = re.compile(r'-?\d+(?:\.\d+)?')



def _normalize_whitespace(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[。\.]{2,}", "。", text)
    text = re.sub(r"、{2,}", "、", text)
    return text.strip()


def _tighten_delimiters(text: str) -> str:
    text = re.sub(r"\s*([、，,；;：:])\s*", r"\1", text)
    text = re.sub(r"\s*[-–—―]\s*", "-", text)
    text = re.sub(r"\s*/\s*", "/", text)
    return text


def _apply_stop_words(text: str) -> str:
    for word in STOP_WORDS:
        text = text.replace(word, "")
    return text


def _apply_literal_rules(text: str) -> str:
    for old, new in LITERAL_RULES:
        text = text.replace(old, new)
    return text


def _normalize_case_label(text: str) -> str:
    def repl(match: re.Match[str]) -> str:
        return f"Case{match.group(1)}: "

    return re.sub(r"ケース(\d{1,3})[:：]\s*", repl, text)


def detect_missing_numbers(original: str, compressed: str) -> List[str]:
    """Return numeric tokens present in original but missing from compressed output."""
    orig_tokens = _NUMBER_PATTERN.findall(original)
    comp_tokens = _NUMBER_PATTERN.findall(compressed)
    if not orig_tokens:
        return []
    orig_counts = Counter(orig_tokens)
    comp_counts = Counter(comp_tokens)
    missing = []
    seen = set()
    for token in orig_tokens:
        if token in seen:
            continue
        if orig_counts[token] > comp_counts.get(token, 0):
            missing.append(token)
        seen.add(token)
    return missing

def sanitize_raw_columns(columns):
    stripped = [col.strip() for col in columns if col]
    if not stripped:
        return ""
    return "、".join(stripped)


def compress_text(text: str) -> str:
    """Apply lightweight but effective compression rules."""
    text = text.replace("，", ",").replace("　", " ")
    text = text.replace("・", "-")
    text = _normalize_case_label(text)
    text = _apply_stop_words(text)
    text = _apply_literal_rules(text)
    text = _tighten_delimiters(text)
    text = _normalize_whitespace(text)
    text = text.replace(": ", ":")
    text = text.replace("(", "（").replace(")", "）")
    text = text.replace(" 、", "、").replace(" 。", "。")
    text = text.replace(" 、", "、").replace(" 。", "。")
    return text
