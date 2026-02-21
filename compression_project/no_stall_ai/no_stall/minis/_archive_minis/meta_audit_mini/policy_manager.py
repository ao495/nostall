"""policy_manager.py - 動的ポリシー制御"""

import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

POLICY_FILE = Path(__file__).parent / "audit_policy.json"

DEFAULT_POLICIES = {
    "micro_repair_threshold": {
        "max_repairs_per_minute": 5,
        "max_restarts_per_hour": 3,
        "cooldown_seconds": 60
    },
    "guard_detection_threshold": {
        "max_block_rate_percent": 50,
        "review_interval_minutes": 30
    },
    "nano_monitoring_threshold": {
        "max_failure_rate_percent": 20,
        "alert_threshold": 50
    },
    "patch_learning_threshold": {
        "max_bias_percent": 70,
        "rebalance_interval_hours": 24
    }
}


class PolicyManager:
    """動的ポリシー管理"""
    
    def __init__(self):
        self.policies = self.load_policies()
    
    def load_policies(self) -> Dict[str, Any]:
        """ポリシーを読み込む"""
        if POLICY_FILE.exists():
            try:
                content = POLICY_FILE.read_text(encoding="utf-8")
                return json.loads(content)
            except Exception:
                return DEFAULT_POLICIES.copy()
        return DEFAULT_POLICIES.copy()
    
    def save_policies(self):
        """ポリシーを保存"""
        POLICY_FILE.parent.mkdir(parents=True, exist_ok=True)
        POLICY_FILE.write_text(
            json.dumps(self.policies, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
    
    def get_policy(self, category: str, key: str, default: Any = None) -> Any:
        """ポリシー値を取得"""
        return self.policies.get(category, {}).get(key, default)
    
    def update_policy(self, category: str, key: str, value: Any):
        """ポリシー値を更新"""
        if category not in self.policies:
            self.policies[category] = {}
        self.policies[category][key] = value
        self.save_policies()
    
    def check_violation(self, category: str, audit_data: Dict[str, Any]) -> Optional[str]:
        """ポリシー違反をチェック"""
        if category == "micro":
            repair_count = audit_data.get("repair_count", 0)
            max_repairs = self.get_policy("micro_repair_threshold", "max_repairs_per_minute", 5)
            if repair_count > max_repairs:
                return f"MicroCore repair count ({repair_count}) exceeds threshold ({max_repairs})"
        
        elif category == "guard":
            block_rate = audit_data.get("block_rate_percent", 0)
            max_rate = self.get_policy("guard_detection_threshold", "max_block_rate_percent", 50)
            if block_rate > max_rate:
                return f"GuardMini block rate ({block_rate}%) exceeds threshold ({max_rate}%)"
        
        elif category == "nano":
            failed_count = audit_data.get("failed_count", 0)
            total = audit_data.get("total_entries", 1)
            failure_rate = (failed_count / total * 100) if total > 0 else 0
            max_rate = self.get_policy("nano_monitoring_threshold", "max_failure_rate_percent", 20)
            if failure_rate > max_rate:
                return f"NanoCore failure rate ({failure_rate:.2f}%) exceeds threshold ({max_rate}%)"
        
        elif category == "patch":
            bias = audit_data.get("learning_bias_percent", 0)
            max_bias = self.get_policy("patch_learning_threshold", "max_bias_percent", 70)
            if bias > max_bias:
                return f"PatchMini learning bias ({bias}%) exceeds threshold ({max_bias}%)"
        
        return None


# シングルトンインスタンス
_policy_manager: Optional[PolicyManager] = None


def get_policy_manager() -> PolicyManager:
    """PolicyManagerのシングルトンインスタンスを取得"""
    global _policy_manager
    if _policy_manager is None:
        _policy_manager = PolicyManager()
    return _policy_manager

