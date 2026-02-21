# cluster_manager/cluster_event.py
"""
cluster_event.py
ログを保存し、NoStall会議で使う材料にもなる
（クラスタの思考ログみたいな位置づけ）
"""
from __future__ import annotations
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict

ROOT_DIR = Path(__file__).resolve().parents[1]
EVENT_LOG_DIR = ROOT_DIR / ".nostall" / "events"
EVENT_LOG_FILE = EVENT_LOG_DIR / "cluster_events.jsonl"


@dataclass
class ClusterEvent:
    timestamp: str
    event_type: str  # repair, health_check, evolution, error
    mini_id: Optional[str]
    action: str
    reason: str
    success: bool
    details: Optional[Dict] = None


class ClusterEventLogger:
    """クラスタイベントロガー"""
    
    def __init__(self):
        EVENT_LOG_DIR.mkdir(parents=True, exist_ok=True)
    
    def log_event(
        self,
        event_type: str,
        action: str,
        reason: str,
        success: bool,
        mini_id: Optional[str] = None,
        details: Optional[Dict] = None
    ):
        """イベントをログに記録"""
        event = ClusterEvent(
            timestamp=datetime.now().isoformat(),
            event_type=event_type,
            mini_id=mini_id,
            action=action,
            reason=reason,
            success=success,
            details=details
        )
        
        # JSONL形式で追記
        with EVENT_LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")
    
    def log_repair(
        self,
        action_type: str,
        mini_id: str,
        reason: str,
        success: bool,
        error: Optional[str] = None
    ):
        """修復イベントをログに記録"""
        details = {"error": error} if error else None
        self.log_event(
            event_type="repair",
            action=action_type,
            reason=reason,
            success=success,
            mini_id=mini_id,
            details=details
        )
    
    def log_health_check(self, issues: List[str], minis_count: int):
        """ヘルスチェックイベントをログに記録"""
        self.log_event(
            event_type="health_check",
            action="check_cluster",
            reason=f"Found {len(issues)} issues in {minis_count} minis",
            success=len(issues) == 0,
            details={"issues": issues, "minis_count": minis_count}
        )
    
    def get_recent_events(self, limit: int = 50) -> List[Dict]:
        """最近のイベントを取得"""
        if not EVENT_LOG_FILE.exists():
            return []
        
        events = []
        try:
            with EVENT_LOG_FILE.open("r", encoding="utf-8") as f:
                lines = f.readlines()
                for line in lines[-limit:]:
                    if line.strip():
                        events.append(json.loads(line))
        except Exception:
            pass
        
        return events
    
    def get_events_by_type(self, event_type: str, limit: int = 100) -> List[Dict]:
        """特定のタイプのイベントを取得"""
        events = self.get_recent_events(limit * 2)
        filtered = [e for e in events if e.get("event_type") == event_type]
        return filtered[-limit:]
    
    def get_repair_summary(self) -> Dict:
        """修復イベントのサマリーを取得"""
        repairs = self.get_events_by_type("repair", limit=1000)
        
        total = len(repairs)
        successful = sum(1 for r in repairs if r.get("success"))
        failed = total - successful
        
        by_action: Dict[str, int] = {}
        for r in repairs:
            action = r.get("action", "unknown")
            by_action[action] = by_action.get(action, 0) + 1
        
        return {
            "total_repairs": total,
            "successful": successful,
            "failed": failed,
            "by_action": by_action
        }

