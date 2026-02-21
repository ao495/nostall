"""verifier_core.py - Guard + QA連携・スコアリング"""

import requests
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

GUARD_URL = "http://127.0.0.1:8407"
QA_URL = "http://127.0.0.1:8406"
LOG_FILE = Path(__file__).parent / "verifier_log.jsonl"


def verify_output(
    content: str,
    source: str = "execution_mini",
    quality_threshold: float = 70.0
) -> Dict[str, Any]:
    """
    外部推論結果をGuardMini + QAMini経由で評価
    
    Parameters
    ----------
    content : str
        評価するコンテンツ
    source : str
        入力元（Mini名など）
    quality_threshold : float
        品質スコアの閾値（デフォルト70）
    
    Returns
    -------
    Dict[str, Any]
        検証結果
    """
    start = time.time()
    result = {
        "source": source,
        "content_length": len(content),
        "content_preview": content[:200] + ("..." if len(content) > 200 else "")
    }
    error = None
    
    try:
        # GuardMiniで安全性チェック
        guard_result = {}
        try:
            guard_resp = requests.get(
                f"{GUARD_URL}/scan",
                params={
                    "input": content[:1000],  # 長すぎる場合は切り詰め
                    "source": source,
                    "check_resources": False
                },
                timeout=10
            )
            if guard_resp.status_code == 200:
                guard_data = guard_resp.json()
                guard_result = guard_data.get("result", {})
            else:
                guard_result = {"error": f"HTTP {guard_resp.status_code}"}
        except Exception as e:
            guard_result = {"error": str(e)}
        
        # QAMiniで品質スコア算出（簡易版）
        # 実際のQAMiniは耐久性レポート用なので、簡易的な品質評価を実行
        qa_result = {}
        try:
            # 簡易品質スコア計算
            quality_score = calculate_quality_score(content)
            qa_result = {
                "quality_score": quality_score,
                "output_length": len(content),
                "has_content": len(content.strip()) > 0,
                "method": "simple_quality_check"
            }
        except Exception as e:
            qa_result = {"error": str(e), "quality_score": 0}
        
        # 総合判定
        safe = guard_result.get("action") == "allowed"
        quality = qa_result.get("quality_score", 0)
        passed = safe and quality >= quality_threshold
        
        result.update({
            "safe": safe,
            "quality_score": quality,
            "passed": passed,
            "guard": guard_result,
            "qa": qa_result,
            "elapsed": round(time.time() - start, 2),
            "timestamp": datetime.now().isoformat()
        })
    
    except Exception as e:
        error = str(e)
        result.update({
            "error": error,
            "safe": False,
            "quality_score": 0,
            "passed": False,
            "elapsed": round(time.time() - start, 2),
            "timestamp": datetime.now().isoformat()
        })
    
    # ログ記録
    log_verification(result)
    
    return result


def calculate_quality_score(content: str) -> float:
    """簡易的な品質スコア計算（0-100）"""
    if not content or len(content.strip()) == 0:
        return 0
    
    score = 50  # ベーススコア
    
    # 長さによる加点
    length = len(content)
    if 50 <= length <= 5000:
        score += 20
    elif length > 5000:
        score += 10
    
    # 構造的な要素のチェック
    if "\n" in content:  # 改行がある（構造化されている）
        score += 10
    
    if any(char.isupper() for char in content[:100]):  # 大文字がある
        score += 5
    
    if "." in content:  # 句点がある（文章らしい）
        score += 10
    
    # エラーっぽい文字列の減点
    error_indicators = ["error", "exception", "failed", "null", "undefined", "traceback"]
    error_count = sum(1 for indicator in error_indicators if indicator in content.lower())
    score -= error_count * 10
    
    # 品質指標の加点
    quality_indicators = ["explanation", "example", "because", "therefore", "however"]
    quality_count = sum(1 for indicator in quality_indicators if indicator in content.lower())
    score += min(quality_count * 3, 15)
    
    return min(100, max(0, score))


def log_verification(result: Dict[str, Any]):
    """検証ログを記録"""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(result, ensure_ascii=False) + "\n")


def get_verification_history(count: int = 10) -> List[Dict[str, Any]]:
    """検証履歴を取得"""
    if not LOG_FILE.exists():
        return []
    
    try:
        content = LOG_FILE.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        history = [json.loads(line) for line in lines[-count:]]
        return history
    except Exception:
        return []


def get_verification_statistics() -> Dict[str, Any]:
    """検証統計を取得"""
    if not LOG_FILE.exists():
        return {
            "total_verifications": 0,
            "passed_count": 0,
            "failed_count": 0,
            "safe_count": 0,
            "unsafe_count": 0
        }
    
    try:
        content = LOG_FILE.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        records = [json.loads(line) for line in lines]
        
        total = len(records)
        passed_count = sum(1 for r in records if r.get("passed", False))
        failed_count = total - passed_count
        safe_count = sum(1 for r in records if r.get("safe", False))
        unsafe_count = total - safe_count
        
        quality_scores = [r.get("quality_score", 0) for r in records if r.get("quality_score")]
        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
        
        return {
            "total_verifications": total,
            "passed_count": passed_count,
            "failed_count": failed_count,
            "pass_rate": round(passed_count / total * 100, 2) if total > 0 else 0,
            "safe_count": safe_count,
            "unsafe_count": unsafe_count,
            "avg_quality_score": round(avg_quality, 2)
        }
    except Exception as e:
        return {
            "total_verifications": 0,
            "passed_count": 0,
            "failed_count": 0,
            "safe_count": 0,
            "unsafe_count": 0,
            "error": str(e)
        }

