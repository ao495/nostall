"""
rules.py - 判断ルール（統計ベース・シンプル版）

判断パターン:
- observe: 様子見（安定している）
- retry: もう一回やる価値あり（成功率50%以上）
- switch_tool: 別CLIに切替推奨（失敗が続いている）
- stop: 人間判断が必要（異常パターン）
"""
from typing import List, Dict, Tuple


def analyze_success_rate(logs: List[Dict], window: int = 10) -> float:
    """
    直近N件の成功率を計算
    
    Args:
        logs: ログレコードのリスト（新しい順）
        window: 分析対象の件数
    
    Returns:
        float: 成功率（0.0-1.0）
    """
    if not logs:
        return 0.0
    
    recent_logs = logs[:window] if len(logs) >= window else logs
    success_count = sum(1 for log in recent_logs if log.get("status") == "success")
    
    return success_count / len(recent_logs) if recent_logs else 0.0


def analyze_error_pattern(logs: List[Dict], window: int = 10) -> Tuple[str, float]:
    """
    エラーパターンを分析
    
    Args:
        logs: ログレコードのリスト（新しい順）
        window: 分析対象の件数
    
    Returns:
        Tuple[str, float]: (エラータイプ, 出現率)
    """
    if not logs:
        return ("unknown", 0.0)
    
    recent_logs = logs[:window] if len(logs) >= window else logs
    error_logs = [log for log in recent_logs if log.get("status") == "error"]
    
    if not error_logs:
        return ("none", 0.0)
    
    # 最も多いエラータイプを取得
    error_types = {}
    for log in error_logs:
        error_type = log.get("error_type") or "unknown"
        error_types[error_type] = error_types.get(error_type, 0) + 1
    
    most_common = max(error_types.items(), key=lambda x: x[1])
    error_rate = len(error_logs) / len(recent_logs)
    
    return (most_common[0], error_rate)


def judge(logs: List[Dict]) -> Dict:
    """
    ログを分析して判断を返す（核心ロジック）
    
    Args:
        logs: ログレコードのリスト（新しい順、時系列順にソート済み想定）
    
    Returns:
        {
            "decision": "observe" | "retry" | "switch_tool" | "stop",
            "reason": "説明文",
            "confidence": 0.0-1.0,
            "metrics": {
                "success_rate": 0.0-1.0,
                "error_type": "string",
                "error_rate": 0.0-1.0
            }
        }
    """
    if not logs:
        return {
            "decision": "stop",
            "reason": "ログが空です。実行履歴が必要です。",
            "confidence": 1.0,
            "metrics": {}
        }
    
    # 統計分析
    success_rate = analyze_success_rate(logs, window=10)
    error_type, error_rate = analyze_error_pattern(logs, window=10)
    
    metrics = {
        "success_rate": round(success_rate, 3),
        "error_type": error_type,
        "error_rate": round(error_rate, 3)
    }
    
    # 判断ロジック（シンプル・明確）
    
    # 1. 成功率80%以上 → 様子見（安定している）
    if success_rate >= 0.8:
        return {
            "decision": "observe",
            "reason": f"直近10回中{int(success_rate * 10)}回成功。安定しています。単発失敗の可能性が高いです。",
            "confidence": round(success_rate, 2),
            "metrics": metrics
        }
    
    # 2. 成功率50%以上80%未満 → 再実行の価値あり
    if success_rate >= 0.5:
        return {
            "decision": "retry",
            "reason": f"成功率{int(success_rate * 100)}%。再実行の価値があります。",
            "confidence": round(success_rate, 2),
            "metrics": metrics
        }
    
    # 3. 成功率50%未満 かつ エラー率70%以上 → ツール切替推奨
    if error_rate >= 0.7:
        return {
            "decision": "switch_tool",
            "reason": f"失敗が続いています（エラー率{int(error_rate * 100)}%）。別のツールへの切替を検討してください。",
            "confidence": round(1.0 - success_rate, 2),
            "metrics": metrics
        }
    
    # 4. その他（異常パターン） → 人間判断が必要
    return {
        "decision": "stop",
        "reason": f"異常なパターンが検出されました（成功率{int(success_rate * 100)}%）。人間による確認が必要です。",
        "confidence": 0.5,
        "metrics": metrics
    }


