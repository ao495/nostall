"""
policy_loader.py
ルール昇格ポリシーの読み込み

rule_promotion_policy.yaml を読み込んで、昇格条件を提供する
"""
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger("rule_lifecycle")


class PromotionPolicy:
    """ルール昇格ポリシー"""
    
    def __init__(self, policy_data: Dict[str, Any]):
        """
        Parameters
        ----------
        policy_data : Dict[str, Any]
            YAMLから読み込んだポリシーデータ
        """
        self.promotion_conditions = policy_data.get("promotion_conditions", {})
        self.suspension_conditions = policy_data.get("suspension_conditions", {})
        self.rollback_conditions = policy_data.get("rollback_conditions", {})
        self.monitoring = policy_data.get("monitoring", {})
    
    def check_promotion_condition(
        self,
        transition: str,
        trial_count: int,
        fail_count: int,
        decision_change_count: int = 0,
        stable_rate: Optional[float] = None
    ) -> bool:
        """
        昇格条件をチェックする
        
        Parameters
        ----------
        transition : str
            遷移タイプ（例: "proposed_to_trial"）
        trial_count : int
            試行回数
        fail_count : int
            失敗回数
        decision_change_count : int
            判断変更回数
        stable_rate : Optional[float]
            安定率
        
        Returns
        -------
        bool
            昇格条件を満たしているかどうか
        """
        condition = self.promotion_conditions.get(transition, {})
        
        if not condition:
            logger.warning(f"[PolicyLoader] Unknown transition: {transition}")
            return False
        
        # 試行回数チェック
        required_trial = condition.get("trial_count", 0)
        if trial_count < required_trial:
            return False
        
        # 失敗回数チェック
        max_fail = condition.get("fail_count", 0)
        if fail_count > max_fail:
            return False
        
        # 判断変更回数チェック
        max_decision_change = condition.get("decision_change_count", 0)
        if decision_change_count > max_decision_change:
            return False
        
        # 安定率チェック
        required_stable_rate = condition.get("stable_rate")
        if required_stable_rate is not None and stable_rate is not None:
            if stable_rate < required_stable_rate:
                return False
        
        return True
    
    def check_suspension_condition(
        self,
        condition_type: str,
        fail_count: int,
        decision_change_count: int = 0,
        instability_detected: bool = False
    ) -> bool:
        """
        停止条件をチェックする
        
        Parameters
        ----------
        condition_type : str
            条件タイプ（例: "on_failure"）
        fail_count : int
            失敗回数
        decision_change_count : int
            判断変更回数
        instability_detected : bool
            不安定性が検出されたかどうか
        
        Returns
        -------
        bool
            停止条件を満たしているかどうか
        """
        condition = self.suspension_conditions.get(condition_type, {})
        
        if not condition:
            logger.warning(f"[PolicyLoader] Unknown suspension condition: {condition_type}")
            return False
        
        # 失敗回数チェック
        max_fail = condition.get("fail_count", float('inf'))
        if fail_count >= max_fail:
            return True
        
        # 判断変更回数チェック
        max_decision_change = condition.get("decision_change_count", float('inf'))
        if decision_change_count >= max_decision_change:
            return True
        
        # 不安定性チェック
        if condition.get("instability_detected", False) and instability_detected:
            return True
        
        return False
    
    def check_rollback_condition(
        self,
        transition: str,
        fail_count: int,
        decision_change_count: int = 0
    ) -> bool:
        """
        ロールバック条件をチェックする
        
        Parameters
        ----------
        transition : str
            遷移タイプ（例: "semi_auto_to_trial"）
        fail_count : int
            失敗回数
        decision_change_count : int
            判断変更回数
        
        Returns
        -------
        bool
            ロールバック条件を満たしているかどうか
        """
        condition = self.rollback_conditions.get(transition, {})
        
        if not condition:
            return False
        
        # 失敗回数チェック
        max_fail = condition.get("fail_count", float('inf'))
        if fail_count >= max_fail:
            return True
        
        # 判断変更回数チェック
        max_decision_change = condition.get("decision_change_count", float('inf'))
        if decision_change_count >= max_decision_change:
            return True
        
        return False


def load_policy(policy_file: Optional[Path] = None) -> PromotionPolicy:
    """
    ポリシーファイルを読み込む
    
    Parameters
    ----------
    policy_file : Optional[Path]
        ポリシーファイルのパス（Noneの場合はデフォルトパス）
    
    Returns
    -------
    PromotionPolicy
        読み込んだポリシー
    """
    if policy_file is None:
        # デフォルト: rule_lifecycle/rule_promotion_policy.yaml
        base_dir = Path(__file__).parent
        policy_file = base_dir / "rule_promotion_policy.yaml"
    
    if not policy_file.exists():
        logger.warning(f"[PolicyLoader] Policy file not found: {policy_file}")
        # デフォルトポリシーを返す
        return PromotionPolicy({})
    
    try:
        with open(policy_file, 'r', encoding='utf-8') as f:
            policy_data = yaml.safe_load(f)
            return PromotionPolicy(policy_data)
    except Exception as e:
        logger.error(f"[PolicyLoader] Failed to load policy: {e}")
        # エラー時はデフォルトポリシーを返す
        return PromotionPolicy({})



