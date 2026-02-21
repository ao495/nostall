"""
rule_lifecycle.py
ルールライフサイクル管理

ルールの状態（提案→仮採用→準自動→本採用）を管理する
"""
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger("rule_lifecycle")


class RuleStatus(Enum):
    """ルールの状態"""
    PROPOSED = "proposed"  # 提案のみ（影響ゼロ）
    TRIAL = "trial"  # 仮採用（影響あり・限定）
    SEMI_AUTO = "semi_auto"  # 準自動（一定条件下で自動適用）
    AUTO = "auto"  # 本採用（デフォルトON）
    SUSPENDED = "suspended"  # 停止（失敗した場合）


class RuleCandidate:
    """ルール候補"""
    def __init__(
        self,
        rule_id: str,
        rule_type: str,
        condition: Dict[str, Any],
        action: Dict[str, Any],
        status: RuleStatus = RuleStatus.PROPOSED
    ):
        self.rule_id = rule_id
        self.rule_type = rule_type  # "drop_context", "filter_text" など
        self.condition = condition  # ルールが適用される条件
        self.action = action  # ルールの動作
        self.status = status
        
        # カウンタ
        self.trial_count: int = 0
        self.safe_count: int = 0
        self.fail_count: int = 0
        
        # メタデータ
        self.created_at: str = datetime.now().isoformat()
        self.last_applied: Optional[str] = None
        self.suspended_reason: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """辞書に変換"""
        return {
            "rule_id": self.rule_id,
            "rule_type": self.rule_type,
            "condition": self.condition,
            "action": self.action,
            "status": self.status.value,
            "trial_count": self.trial_count,
            "safe_count": self.safe_count,
            "fail_count": self.fail_count,
            "created_at": self.created_at,
            "last_applied": self.last_applied,
            "suspended_reason": self.suspended_reason
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RuleCandidate":
        """辞書から作成"""
        rule = cls(
            rule_id=data["rule_id"],
            rule_type=data["rule_type"],
            condition=data["condition"],
            action=data["action"],
            status=RuleStatus(data.get("status", "proposed"))
        )
        rule.trial_count = data.get("trial_count", 0)
        rule.safe_count = data.get("safe_count", 0)
        rule.fail_count = data.get("fail_count", 0)
        rule.created_at = data.get("created_at", datetime.now().isoformat())
        rule.last_applied = data.get("last_applied")
        rule.suspended_reason = data.get("suspended_reason")
        return rule


class RuleLifecycleManager:
    """ルールライフサイクル管理"""
    
    def __init__(self, rules_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        rules_dir : Optional[Path]
            ルールファイルを保存するディレクトリ
        """
        if rules_dir is None:
            # デフォルト: logs/rule_lifecycle
            base_dir = Path(__file__).parent.parent.parent.parent
            rules_dir = base_dir / "logs" / "rule_lifecycle"
        
        self.rules_dir = rules_dir
        self.rules_dir.mkdir(parents=True, exist_ok=True)
        
        # rule_lifecycle.jsonとして保存
        self.rules_file = self.rules_dir / "rule_lifecycle.json"
        self.rules: Dict[str, RuleCandidate] = {}
        
        # ルールを読み込む
        self.load_rules()
    
    def load_rules(self):
        """ルールを読み込む"""
        if self.rules_file.exists():
            try:
                with open(self.rules_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.rules = {
                        rule_id: RuleCandidate.from_dict(rule_data)
                        for rule_id, rule_data in data.items()
                    }
            except Exception as e:
                logger.error(f"[RuleLifecycle] Failed to load rules: {e}")
                self.rules = {}
        else:
            self.rules = {}
    
    def save_rules(self):
        """ルールを保存する（rule_lifecycle.jsonとして保存）"""
        try:
            data = {
                rule_id: rule.to_dict()
                for rule_id, rule in self.rules.items()
            }
            with open(self.rules_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"[RuleLifecycle] Failed to save rules: {e}")
    
    def add_rule_candidate(
        self,
        rule_type: str,
        condition: Dict[str, Any],
        action: Dict[str, Any],
        rule_id: Optional[str] = None
    ) -> RuleCandidate:
        """
        ルール候補を追加する
        
        Parameters
        ----------
        rule_type : str
            ルールタイプ
        condition : Dict[str, Any]
            適用条件
        action : Dict[str, Any]
            動作
        rule_id : Optional[str]
            ルールID（Noneの場合は自動生成）
        
        Returns
        -------
        RuleCandidate
            追加されたルール候補
        """
        if rule_id is None:
            rule_id = f"{rule_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        rule = RuleCandidate(
            rule_id=rule_id,
            rule_type=rule_type,
            condition=condition,
            action=action,
            status=RuleStatus.PROPOSED
        )
        
        self.rules[rule_id] = rule
        self.save_rules()
        
        logger.info(f"[RuleLifecycle] Added rule candidate: {rule_id}")
        return rule
    
    def record_trial(self, rule_id: str, success: bool):
        """
        試行結果を記録する
        
        Parameters
        ----------
        rule_id : str
            ルールID
        success : bool
            成功したかどうか
        """
        if rule_id not in self.rules:
            logger.warning(f"[RuleLifecycle] Rule not found: {rule_id}")
            return
        
        rule = self.rules[rule_id]
        rule.trial_count += 1
        
        if success:
            rule.safe_count += 1
        else:
            rule.fail_count += 1
        
        rule.last_applied = datetime.now().isoformat()
        self.save_rules()
    
    def promote_rule(self, rule_id: str, target_status: RuleStatus) -> bool:
        """
        ルールを昇格する
        
        Parameters
        ----------
        rule_id : str
            ルールID
        target_status : RuleStatus
            目標状態
        
        Returns
        -------
        bool
            昇格成功したかどうか
        """
        if rule_id not in self.rules:
            logger.warning(f"[RuleLifecycle] Rule not found: {rule_id}")
            return False
        
        rule = self.rules[rule_id]
        
        # 昇格可能かチェック
        if not self._can_promote(rule, target_status):
            logger.warning(f"[RuleLifecycle] Cannot promote rule {rule_id} to {target_status.value}")
            return False
        
        rule.status = target_status
        self.save_rules()
        
        logger.info(f"[RuleLifecycle] Promoted rule {rule_id} to {target_status.value}")
        return True
    
    def suspend_rule(self, rule_id: str, reason: str):
        """
        ルールを停止する（失敗した場合）
        
        Parameters
        ----------
        rule_id : str
            ルールID
        reason : str
            停止理由
        """
        if rule_id not in self.rules:
            logger.warning(f"[RuleLifecycle] Rule not found: {rule_id}")
            return
        
        rule = self.rules[rule_id]
        rule.status = RuleStatus.SUSPENDED
        rule.suspended_reason = reason
        self.save_rules()
        
        logger.info(f"[RuleLifecycle] Suspended rule {rule_id}: {reason}")
    
    def _can_promote(self, rule: RuleCandidate, target_status: RuleStatus) -> bool:
        """
        昇格可能かチェック
        
        Parameters
        ----------
        rule : RuleCandidate
            ルール候補
        target_status : RuleStatus
            目標状態
        
        Returns
        -------
        bool
            昇格可能かどうか
        """
        # SUSPENDEDからは昇格できない
        if rule.status == RuleStatus.SUSPENDED:
            return False
        
        # 現在の状態から目標状態への昇格をチェック
        status_order = [
            RuleStatus.PROPOSED,
            RuleStatus.TRIAL,
            RuleStatus.SEMI_AUTO,
            RuleStatus.AUTO
        ]
        
        current_idx = status_order.index(rule.status) if rule.status in status_order else -1
        target_idx = status_order.index(target_status) if target_status in status_order else -1
        
        if target_idx <= current_idx:
            return False  # 降格は不可（この実装では）
        
        # 昇格条件をチェック
        if target_status == RuleStatus.AUTO:
            # 本採用への昇格条件
            return (
                rule.trial_count >= 50 and
                rule.fail_count == 0 and
                rule.trial_count > 0
            )
        elif target_status == RuleStatus.SEMI_AUTO:
            # 準自動への昇格条件
            return (
                rule.trial_count >= 20 and
                rule.fail_count == 0 and
                rule.trial_count > 0
            )
        elif target_status == RuleStatus.TRIAL:
            # 仮採用への昇格条件（緩い）
            return True
        
        return False
    
    def check_auto_promotion(self) -> List[str]:
        """
        自動昇格可能なルールをチェックする
        
        Returns
        -------
        List[str]
            自動昇格可能なルールIDのリスト
        """
        promotable_rules = []
        
        for rule_id, rule in self.rules.items():
            if rule.status == RuleStatus.SUSPENDED:
                continue
            
            # 現在の状態から次の状態への昇格をチェック
            status_order = [
                RuleStatus.PROPOSED,
                RuleStatus.TRIAL,
                RuleStatus.SEMI_AUTO,
                RuleStatus.AUTO
            ]
            
            current_idx = status_order.index(rule.status) if rule.status in status_order else -1
            if current_idx < 0 or current_idx >= len(status_order) - 1:
                continue
            
            next_status = status_order[current_idx + 1]
            if self._can_promote(rule, next_status):
                promotable_rules.append(rule_id)
        
        return promotable_rules
    
    def get_rules_by_status(self, status: RuleStatus) -> List[RuleCandidate]:
        """
        状態でフィルタしてルールを取得する
        
        Parameters
        ----------
        status : RuleStatus
            状態
        
        Returns
        -------
        List[RuleCandidate]
            該当するルールのリスト
        """
        return [rule for rule in self.rules.values() if rule.status == status]

