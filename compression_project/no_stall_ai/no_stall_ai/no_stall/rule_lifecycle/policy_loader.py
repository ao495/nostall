"""
policy_loader.py
ルール昇格ポリシーの読み込み
"""
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger("policy_loader")


class PromotionPolicy:
    """昇格ポリシー"""
    def __init__(self, policy_data: Dict[str, Any]):
        self.promotion_conditions = policy_data.get("promotion_conditions", {})
        self.suspension_conditions = policy_data.get("suspension_conditions", {})
        self.rollback_conditions = policy_data.get("rollback_conditions", {})
        self.monitoring = policy_data.get("monitoring", {
            "check_interval_seconds": 300,
            "batch_size": 10
        })
    
    def get_promotion_condition(self, transition: str) -> Dict[str, Any]:
        """
        昇格条件を取得する
        
        Parameters
        ----------
        transition : str
            遷移名（例: "proposed_to_trial"）
        
        Returns
        -------
        Dict[str, Any]
            昇格条件
        """
        return self.promotion_conditions.get(transition, {})
    
    def get_suspension_condition(self, condition_name: str) -> Dict[str, Any]:
        """
        停止条件を取得する
        
        Parameters
        ----------
        condition_name : str
            条件名（例: "on_failure"）
        
        Returns
        -------
        Dict[str, Any]
            停止条件
        """
        return self.suspension_conditions.get(condition_name, {})


def load_policy(policy_file: Optional[Path] = None) -> PromotionPolicy:
    """
    ポリシーファイルを読み込む
    
    Parameters
    ----------
    policy_file : Optional[Path]
        ポリシーファイルのパス（Noneの場合はデフォルトパスを使用）
    
    Returns
    -------
    PromotionPolicy
        読み込んだポリシー
    """
    if policy_file is None:
        # デフォルト: rule_lifecycle/rule_promotion_policy.yaml
        policy_file = Path(__file__).parent / "rule_promotion_policy.yaml"
    
    try:
        with open(policy_file, 'r', encoding='utf-8') as f:
            policy_data = yaml.safe_load(f)
        
        return PromotionPolicy(policy_data)
    except FileNotFoundError:
        logger.warning(f"[PolicyLoader] Policy file not found: {policy_file}, using defaults")
        # デフォルトポリシーを返す
        return PromotionPolicy({})
    except Exception as e:
        logger.error(f"[PolicyLoader] Failed to load policy: {e}")
        return PromotionPolicy({})



