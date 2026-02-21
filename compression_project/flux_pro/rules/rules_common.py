"""共通処理""" 
import re

def normalize_text(text: str) -> str:
    text = text.replace("　", " ")
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def preserve_numbers_and_units(text: str) -> str:
    # TODO: 数字＋単位や日付保持用の正規表現
    return text

def filter_common(text: str) -> dict:
    """共通ルールを適用するフィルタ"""
    # TODO: 実際の共通ルールをここに追加
    return {
        "id": None,
        "input": text,
        "compressed": text.strip(),  # 仮に前後の空白を削除
        "ratio": 1.0,
        "success": True
    }
