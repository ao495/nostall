"""
stability_judge_core.py
StabilityJudgeMini Core - 挙動一致率を評価するコアロジック

N回の実行結果から、挙動の安定性を判定する
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

logger = logging.getLogger("stability_judge_core")


class StabilityResult:
    """安定性評価結果"""
    def __init__(self):
        self.trial_count: int = 0
        self.decision_change_count: int = 0
        self.instability_detected: bool = False
        self.decision_match_rate: float = 0.0
        self.stable_rate: float = 0.0
        self.safe_to_apply: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """辞書に変換"""
        return {
            "trial_count": self.trial_count,
            "decision_change_count": self.decision_change_count,
            "instability_detected": self.instability_detected,
            "decision_match_rate": self.decision_match_rate,
            "stable_rate": self.stable_rate,
            "safe_to_apply": self.safe_to_apply
        }


def judge_stability(
    comparison_results: List[Dict[str, Any]],
    stability_threshold: float = 0.8
) -> StabilityResult:
    """
    比較結果のリストから安定性を判定する
    
    Parameters
    ----------
    comparison_results : List[Dict[str, Any]]
        ShadowRunMiniの比較結果のリスト
        各要素は compare_behaviors() の戻り値
    stability_threshold : float
        安定とみなす閾値（0.0-1.0）
    
    Returns
    -------
    StabilityResult
        安定性評価結果
    """
    result = StabilityResult()
    result.trial_count = len(comparison_results)
    
    if result.trial_count == 0:
        result.instability_detected = True
        return result
    
    # 各試行の結果を集計
    decision_match_count = 0
    behavior_stable_count = 0
    
    for comparison in comparison_results:
        if comparison.get("decision_match", False):
            decision_match_count += 1
        else:
            result.decision_change_count += 1
        
        if comparison.get("behavior_stable", False):
            behavior_stable_count += 1
    
    # 一致率を計算
    result.decision_match_rate = decision_match_count / result.trial_count
    result.stable_rate = behavior_stable_count / result.trial_count
    
    # 不安定性の検出
    # - decisionが変わった回数が多い
    # - 挙動が安定している回数が少ない
    result.instability_detected = (
        result.decision_change_count > 0 or
        result.stable_rate < stability_threshold
    )
    
    # 適用しても安全かの判定
    # - decisionが変わっていない
    # - 挙動が安定している割合が閾値以上
    result.safe_to_apply = (
        result.decision_change_count == 0 and
        result.stable_rate >= stability_threshold
    )
    
    return result


def judge_from_shadow_run_results(
    shadow_run_results: Dict[str, Any]
) -> StabilityResult:
    """
    ShadowRunMiniのバッチ比較結果から安定性を判定する
    
    Parameters
    ----------
    shadow_run_results : Dict[str, Any]
        batch_compare() の戻り値
    
    Returns
    -------
    StabilityResult
        安定性評価結果
    """
    result = StabilityResult()
    
    result.trial_count = shadow_run_results.get("trial_count", 0)
    result.decision_change_count = shadow_run_results.get("decision_change_count", 0)
    
    stable_count = shadow_run_results.get("stable_count", 0)
    if result.trial_count > 0:
        result.stable_rate = stable_count / result.trial_count
        result.decision_match_rate = 1.0 - (result.decision_change_count / result.trial_count)
    
    # 不安定性の検出
    result.instability_detected = (
        result.decision_change_count > 0 or
        result.stable_rate < 0.8
    )
    
    # 適用しても安全かの判定
    result.safe_to_apply = shadow_run_results.get("safe_to_apply", False)
    
    return result


def generate_stability_report(
    stability_result: StabilityResult,
    shadow_run_results: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    安定性評価レポートを生成する
    
    Parameters
    ----------
    stability_result : StabilityResult
        安定性評価結果
    shadow_run_results : Optional[Dict[str, Any]]
        ShadowRunMiniの結果（詳細情報用）
    
    Returns
    -------
    Dict[str, Any]
        レポート
    """
    report = {
        "judgement_time": datetime.now().isoformat(),
        "trial_count": stability_result.trial_count,
        "decision_change_count": stability_result.decision_change_count,
        "instability_detected": stability_result.instability_detected,
        "decision_match_rate": stability_result.decision_match_rate,
        "stable_rate": stability_result.stable_rate,
        "safe_to_apply": stability_result.safe_to_apply,
        "summary": ""
    }
    
    # サマリを生成
    if stability_result.safe_to_apply:
        report["summary"] = "挙動は安定しており、適用しても安全と判定されます"
    elif stability_result.decision_change_count > 0:
        report["summary"] = f"decisionが{stability_result.decision_change_count}回変更されています。適用は推奨されません"
    elif stability_result.stable_rate < 0.8:
        report["summary"] = f"挙動の安定率が{stability_result.stable_rate:.2%}と低いため、適用は推奨されません"
    else:
        report["summary"] = "判定不能"
    
    # 詳細情報があれば追加
    if shadow_run_results:
        report["details"] = {
            "average_behavior_stable": shadow_run_results.get("average_behavior_stable", 0.0),
            "results": shadow_run_results.get("results", [])
        }
    
    return report



