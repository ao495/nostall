"""
shadow_run_core.py
ShadowRunMini Core - 影の実行で影響を検証するコアロジック

削った版と削らない版を並行で実行し、挙動を比較する
"""
import asyncio
import httpx
from typing import Dict, Any, Optional, List
from datetime import datetime
import logging

logger = logging.getLogger("shadow_run_core")

# Commander API のベースURL
COMMANDER_API_BASE = "http://127.0.0.1:8200"


class ShadowRunResult:
    """影の実行結果"""
    def __init__(self):
        self.status: Optional[str] = None
        self.decision: Optional[str] = None  # STOP / PROCEED / ERROR
        self.response: Optional[Dict[str, Any]] = None
        self.retry_count: int = 0
        self.timeout: bool = False
        self.error: Optional[str] = None
        self.execution_time: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """辞書に変換"""
        return {
            "status": self.status,
            "decision": self.decision,
            "retry_count": self.retry_count,
            "timeout": self.timeout,
            "error": self.error,
            "execution_time": self.execution_time
        }


async def execute_shadow_run(
    text: str,
    operation: str = "clarify",
    timeout: float = 60.0
) -> ShadowRunResult:
    """
    影の実行を実行（本番には影響しない）
    
    Parameters
    ----------
    text : str
        実行するテキスト
    operation : str
        操作タイプ（clarify, check等）
    timeout : float
        タイムアウト時間（秒）
    
    Returns
    -------
    ShadowRunResult
        実行結果
    """
    result = ShadowRunResult()
    start_time = datetime.now()
    
    url = f"{COMMANDER_API_BASE}/commander/run"
    request_data = {
        "text": text,
        "operation": operation,
        "max_retries": 3
    }
    
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, json=request_data)
            
            if response.status_code != 200:
                result.status = "error"
                result.decision = "ERROR"
                result.error = f"API returned status {response.status_code}"
                return result
            
            response_data = response.json()
            result.response = response_data
            result.status = response_data.get("status", "unknown")
            
            # decisionの判定
            # Commander APIのレスポンスから判断
            # 実際の実装では、response_dataの構造に応じて調整が必要
            if result.status == "error":
                result.decision = "ERROR"
            elif result.status == "ok":
                # STOP/PROCEEDの判定（レスポンスから推測）
                # 実際の実装では、レスポンスの構造に応じて調整
                result.decision = "PROCEED"  # デフォルト
            else:
                result.decision = "UNKNOWN"
            
            end_time = datetime.now()
            result.execution_time = (end_time - start_time).total_seconds()
            
    except httpx.TimeoutException:
        result.status = "error"
        result.decision = "ERROR"
        result.timeout = True
        result.error = "Request timeout"
    except httpx.ConnectError:
        result.status = "error"
        result.decision = "ERROR"
        result.error = "Commander APIに接続できません"
    except Exception as e:
        result.status = "error"
        result.decision = "ERROR"
        result.error = str(e)
        logger.error(f"[ShadowRunCore] Execution failed: {e}")
    
    return result


async def compare_behaviors(
    original_text: str,
    reduced_text: str,
    operation: str = "clarify"
) -> Dict[str, Any]:
    """
    削った版と削らない版を並行で実行し、挙動を比較する
    
    Parameters
    ----------
    original_text : str
        元のテキスト（削らない版）
    reduced_text : str
        削った版のテキスト
    operation : str
        操作タイプ
    
    Returns
    -------
    Dict[str, Any]
        比較結果
        {
            "original": ShadowRunResult,
            "reduced": ShadowRunResult,
            "decision_match": bool,  # decisionが一致しているか
            "behavior_stable": bool,  # 挙動が安定しているか
            "safe_to_apply": bool  # 適用しても安全か
        }
    """
    # 並行で実行
    original_task = execute_shadow_run(original_text, operation)
    reduced_task = execute_shadow_run(reduced_text, operation)
    
    original_result, reduced_result = await asyncio.gather(
        original_task,
        reduced_task,
        return_exceptions=True
    )
    
    # 例外処理
    if isinstance(original_result, Exception):
        original_result = ShadowRunResult()
        original_result.status = "error"
        original_result.decision = "ERROR"
        original_result.error = str(original_result)
    
    if isinstance(reduced_result, Exception):
        reduced_result = ShadowRunResult()
        reduced_result.status = "error"
        reduced_result.decision = "ERROR"
        reduced_result.error = str(reduced_result)
    
    # 比較
    decision_match = (
        original_result.decision == reduced_result.decision and
        original_result.decision != "ERROR"
    )
    
    # 挙動が安定しているかの判定
    # - decisionが一致
    # - エラーがない（または両方とも同じエラー）
    # - timeoutが増えていない
    behavior_stable = (
        decision_match and
        not reduced_result.timeout and
        reduced_result.status != "error"
    )
    
    # 適用しても安全かの判定
    # - 挙動が安定している
    # - 実行時間が極端に増えていない（2倍以内）
    execution_time_safe = True
    if original_result.execution_time and reduced_result.execution_time:
        time_ratio = reduced_result.execution_time / original_result.execution_time
        execution_time_safe = time_ratio <= 2.0
    
    safe_to_apply = behavior_stable and execution_time_safe
    
    return {
        "original": original_result.to_dict(),
        "reduced": reduced_result.to_dict(),
        "decision_match": decision_match,
        "behavior_stable": behavior_stable,
        "safe_to_apply": safe_to_apply,
        "comparison_time": datetime.now().isoformat()
    }


async def batch_compare(
    original_text: str,
    reduced_text: str,
    operation: str = "clarify",
    n_trials: int = 3
) -> Dict[str, Any]:
    """
    複数回実行して挙動の安定性を評価する
    
    Parameters
    ----------
    original_text : str
        元のテキスト
    reduced_text : str
        削った版のテキスト
    operation : str
        操作タイプ
    n_trials : int
        試行回数
    
    Returns
    -------
    Dict[str, Any]
        バッチ比較結果
        {
            "trial_count": int,
            "stable_count": int,  # 安定していた回数
            "decision_change_count": int,  # decisionが変わった回数
            "average_behavior_stable": float,  # 平均的な挙動安定度
            "safe_to_apply": bool
        }
    """
    results = []
    stable_count = 0
    decision_change_count = 0
    
    for i in range(n_trials):
        comparison = await compare_behaviors(original_text, reduced_text, operation)
        results.append(comparison)
        
        if comparison["behavior_stable"]:
            stable_count += 1
        if not comparison["decision_match"]:
            decision_change_count += 1
        
        # 試行間に少し間隔を空ける
        if i < n_trials - 1:
            await asyncio.sleep(0.5)
    
    average_stable = stable_count / n_trials
    safe_to_apply = (
        decision_change_count == 0 and
        average_stable >= 0.8  # 80%以上で安定とみなす
    )
    
    return {
        "trial_count": n_trials,
        "stable_count": stable_count,
        "decision_change_count": decision_change_count,
        "average_behavior_stable": average_stable,
        "safe_to_apply": safe_to_apply,
        "results": results
    }



