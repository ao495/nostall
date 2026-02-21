"""
health_score.py
健康スコア算出モジュール
"""
from typing import Dict, Any


def compute_score(results: Dict[str, Any]) -> int:
    """
    テスト結果から健康スコアを計算
    
    Parameters
    ----------
    results : dict
        APIテスト結果の辞書
    
    Returns
    -------
    int
        健康スコア（0-100）
    """
    score = 0
    total_tests = len(results)
    
    if total_tests == 0:
        return 0
    
    points_per_test = 100 / total_tests
    
    for name, result in results.items():
        status = result.get("status")
        
        # 200-299のステータスコードは成功
        if status and 200 <= status < 300:
            score += points_per_test
        # 500番台は部分的に減点
        elif status and 500 <= status < 600:
            score += points_per_test * 0.3  # 30%の点数
        # その他のエラーは0点
    
    return int(score)


def get_status_emoji(score: int) -> str:
    """スコアに応じたステータスマークを返す"""
    if score >= 90:
        return "[GOOD]"
    elif score >= 70:
        return "[FAIR]"
    elif score >= 50:
        return "[POOR]"
    else:
        return "[BAD]"

