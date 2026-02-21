"""
共通ユーティリティ関数
"""
from typing import List


def is_stable_answers(history: List[str]) -> bool:
    """
    直近2つの回答が「ほぼ同じ」なら安定とみなす。
    まずは超シンプルに「完全一致 or 長さ差だけで判定」で十分。
    """
    if len(history) < 2:
        return False
    a = history[-1].strip()
    b = history[-2].strip()
    if not a or not b:
        return False
    if a == b:
        return True
    # 長さ差が小さければ安定っぽいとみなす（緩め）
    la, lb = len(a), len(b)
    if la == 0 or lb == 0:
        return False
    diff = abs(la - lb) / max(la, lb)
    return diff < 0.05  # 5%未満

