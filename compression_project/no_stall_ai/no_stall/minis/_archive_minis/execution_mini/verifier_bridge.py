"""verifier_bridge.py - 品質＋安全性検証（QAMini/GuardMiniとの連携）"""

import requests
from typing import Dict, Any, Optional

GUARD_URL = "http://127.0.0.1:8407"
QA_URL = "http://127.0.0.1:8406"


def verify_output(
    output: str,
    source: str = "execution_mini",
    check_resources: bool = False
) -> Dict[str, Any]:
    """
    Guard + QAで結果を評価
    
    Parameters
    ----------
    output : str
        検証する出力文字列
    source : str
        入力元
    check_resources : bool
        リソース監視を有効にするか
    
    Returns
    -------
    Dict[str, Any]
        検証結果
    """
    guard_result = {}
    qa_result = {}
    safe = False
    
    # GuardMiniで安全性チェック
    try:
        guard_resp = requests.get(
            f"{GUARD_URL}/scan",
            params={
                "input": output[:1000],  # 長すぎる場合は切り詰め
                "source": source,
                "check_resources": check_resources
            },
            timeout=5
        )
        if guard_resp.status_code == 200:
            guard_data = guard_resp.json()
            guard_result = guard_data.get("result", {})
    except Exception as e:
        guard_result = {"error": str(e)}
    
    # QAMiniで品質チェック（簡易版）
    # 実際のQAMiniは耐久性レポート用なので、ここでは簡易的な品質スコアを計算
    try:
        # 出力の長さ、構造などを簡易評価
        quality_score = calculate_simple_quality_score(output)
        qa_result = {
            "quality_score": quality_score,
            "output_length": len(output),
            "has_content": len(output.strip()) > 0
        }
    except Exception as e:
        qa_result = {"error": str(e)}
    
    # 安全性判定
    guard_action = guard_result.get("action", "unknown")
    quality_score = qa_result.get("quality_score", 0)
    safe = (guard_action == "allowed" and quality_score > 50)
    
    return {
        "guard": guard_result,
        "qa": qa_result,
        "safe": safe,
        "verification_passed": safe
    }


def calculate_simple_quality_score(output: str) -> float:
    """簡易的な品質スコア計算（0-100）"""
    if not output or len(output.strip()) == 0:
        return 0
    
    score = 50  # ベーススコア
    
    # 長さによる加点
    length = len(output)
    if 50 <= length <= 5000:
        score += 20
    elif length > 5000:
        score += 10
    
    # 構造的な要素のチェック
    if "\n" in output:  # 改行がある（構造化されている）
        score += 10
    
    if any(char.isupper() for char in output[:100]):  # 大文字がある
        score += 5
    
    if "." in output:  # 句点がある（文章らしい）
        score += 10
    
    # エラーっぽい文字列の減点
    error_indicators = ["error", "exception", "failed", "null", "undefined"]
    if any(indicator in output.lower() for indicator in error_indicators):
        score -= 20
    
    return min(100, max(0, score))


def verify_with_guard_qa(
    output: str,
    source: str = "execution_mini"
) -> Dict[str, Any]:
    """
    Guard + QAで結果を評価（エイリアス）
    """
    return verify_output(output, source)

