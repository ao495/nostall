# cluster_manager/auto_repair.py
"""
auto_repair.py
状態異常を検知したら「どのMiniを、どんなパッチで直すか」を実行
"""
from __future__ import annotations
import time
import subprocess
import requests
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass

from .health_monitor import check_cluster_health, ClusterHealth, MiniHealth
from .mini_scanner import MiniInfo, load_cache, scan_and_cache
from .cluster_launcher import launch_one
from .cluster_event import ClusterEventLogger
from .memory_manager import get_mini_stats, load_cluster_state

ROOT_DIR = Path(__file__).resolve().parents[1]
HUB_API_URL = "http://127.0.0.1:8100"
COMMANDER_API_URL = "http://127.0.0.1:8200"


@dataclass
class RepairAction:
    action_type: str  # restart, reregister, patch_depth, create_mini
    mini_id: str
    reason: str
    success: bool = False
    error: Optional[str] = None


class AutoRepair:
    """自動修復エンジン"""
    
    def __init__(self):
        self.repair_history: List[RepairAction] = []
        self.max_retries = 3
        self.event_logger = ClusterEventLogger()
    
    def repair_all(self) -> List[RepairAction]:
        """クラスタ全体をチェックして修復"""
        health = check_cluster_health()
        actions: List[RepairAction] = []
        
        # Hub/Commanderがダウンしている場合は修復不可
        if not health.hub_ok:
            actions.append(RepairAction(
                action_type="error",
                mini_id="hub",
                reason="Hub is down - cannot repair",
                success=False,
                error="Hub port 8100 is not responding"
            ))
            return actions
        
        # 1. depth不整合の修復
        for mini_id in health.depth_mismatches:
            action = self.repair_depth_mismatch(mini_id, health)
            if action:
                actions.append(action)
        
        # 2. 必須Miniが欠けている場合の修復
        for required in health.missing_required:
            if required == "clarify_depth_0":
                action = self.repair_missing_clarify_depth0(health)
                if action:
                    actions.append(action)
        
        # 3. エラー状態のMiniを再起動
        for mini_id, mini_health in health.minis.items():
            if mini_health.status == "error":
                action = self.repair_error_mini(mini_id, mini_health)
                if action:
                    actions.append(action)
        
        # 4. stale状態のMiniを再起動（3回以上エラーなら）
        for mini_id, mini_health in health.minis.items():
            if mini_health.status == "stale" and mini_health.error_count >= 3:
                action = self.repair_stale_mini(mini_id, mini_health)
                if action:
                    actions.append(action)
        
        # 5. handshake失敗の修復（Hub接続テスト）
        for mini_id, mini_health in health.minis.items():
            if mini_health.status == "error" and mini_health.port:
                action = self.repair_handshake_failure(mini_id, mini_health)
                if action:
                    actions.append(action)
        
        self.repair_history.extend(actions)
        
        # ヘルスチェックイベントをログに記録
        if actions:
            self.event_logger.log_health_check(
                issues=[a.reason for a in actions],
                minis_count=len(health.minis)
            )
        
        return actions
    
    def repair_depth_mismatch(self, mini_id: str, health: ClusterHealth) -> Optional[RepairAction]:
        """depth不整合を修復"""
        try:
            # Hubから正しいdepthを取得
            hub_mini = None
            hub_info = requests.get(f"{HUB_API_URL}/api/minis/list", timeout=2).json()
            minis_dict = hub_info.get("minis", {})
            hub_mini = minis_dict.get(mini_id)
            
            if not hub_mini:
                action = RepairAction(
                    action_type="patch_depth",
                    mini_id=mini_id,
                    reason="depth mismatch",
                    success=False,
                    error="Mini not found in Hub"
                )
                self.event_logger.log_repair("patch_depth", mini_id, action.reason, False, "Mini not found in Hub")
                return action
            
            hub_depth = hub_mini.get("depth")
            
            # Commander側にパッチを送信（実際にはMiniを再登録）
            # Miniを再起動してHubに再登録させる
            mini_info = self._find_mini_info(mini_id)
            if mini_info:
                launch_one(mini_info)
                time.sleep(2)  # 起動待機
                
                action = RepairAction(
                    action_type="reregister",
                    mini_id=mini_id,
                    reason=f"depth mismatch (patched to depth {hub_depth})",
                    success=True
                )
                self.event_logger.log_repair("reregister", mini_id, action.reason, True)
                return action
        except Exception as e:
            return RepairAction(
                action_type="patch_depth",
                mini_id=mini_id,
                reason="depth mismatch",
                success=False,
                error=str(e)
            )
        return None
    
    def repair_missing_clarify_depth0(self, health: ClusterHealth) -> Optional[RepairAction]:
        """depth 0のClarify Miniが欠けている場合の修復"""
        try:
            # 既存のClarify Miniを探す
            minis = load_cache()
            clarify_minis = [m for m in minis if m.role == "clarify"]
            
            if not clarify_minis:
                return RepairAction(
                    action_type="create_mini",
                    mini_id="clarify_depth_0",
                    reason="Missing required Clarify depth 0",
                    success=False,
                    error="No Clarify Mini found to clone"
                )
            
            # 最初のClarify Miniを起動（depth 0として登録されるはず）
            clarify_mini = clarify_minis[0]
            launch_one(clarify_mini)
            time.sleep(2)
            
            action = RepairAction(
                action_type="create_mini",
                mini_id=clarify_mini.id,
                reason="Missing required Clarify depth 0 - started existing Clarify Mini",
                success=True
            )
            self.event_logger.log_repair("create_mini", clarify_mini.id, action.reason, True)
            return action
        except Exception as e:
            return RepairAction(
                action_type="create_mini",
                mini_id="clarify_depth_0",
                reason="Missing required Clarify depth 0",
                success=False,
                error=str(e)
            )
    
    def repair_error_mini(self, mini_id: str, mini_health: MiniHealth) -> Optional[RepairAction]:
        """エラー状態のMiniを再起動"""
        try:
            mini_info = self._find_mini_info(mini_id)
            if not mini_info:
                return RepairAction(
                    action_type="restart",
                    mini_id=mini_id,
                    reason="error state",
                    success=False,
                    error="Mini script not found"
                )
            
            # 再起動
            launch_one(mini_info)
            time.sleep(2)
            
            action = RepairAction(
                action_type="restart",
                mini_id=mini_id,
                reason="error state",
                success=True
            )
            self.event_logger.log_repair("restart", mini_id, action.reason, True)
            return action
        except Exception as e:
            return RepairAction(
                action_type="restart",
                mini_id=mini_id,
                reason="error state",
                success=False,
                error=str(e)
            )
    
    def repair_stale_mini(self, mini_id: str, mini_health: MiniHealth) -> Optional[RepairAction]:
        """stale状態のMiniを再起動"""
        try:
            mini_info = self._find_mini_info(mini_id)
            if not mini_info:
                return None
            
            # 再起動
            launch_one(mini_info)
            time.sleep(2)
            
            action = RepairAction(
                action_type="restart",
                mini_id=mini_id,
                reason=f"stale state (delay={mini_health.delay_sec:.1f}s)",
                success=True
            )
            self.event_logger.log_repair("restart", mini_id, action.reason, True)
            return action
        except Exception as e:
            return RepairAction(
                action_type="restart",
                mini_id=mini_id,
                reason="stale state",
                success=False,
                error=str(e)
            )
    
    def repair_handshake_failure(self, mini_id: str, mini_health: MiniHealth) -> Optional[RepairAction]:
        """handshake失敗を修復（Hub接続テスト→再起動）"""
        try:
            # Hub接続テスト
            hub_ok = requests.get(f"{HUB_API_URL}/api/status", timeout=2).status_code == 200
            if not hub_ok:
                return RepairAction(
                    action_type="error",
                    mini_id=mini_id,
                    reason="handshake failure",
                    success=False,
                    error="Hub is not responding"
                )
            
            # Miniを再起動
            mini_info = self._find_mini_info(mini_id)
            if mini_info:
                launch_one(mini_info)
                time.sleep(2)
                
                action = RepairAction(
                    action_type="restart",
                    mini_id=mini_id,
                    reason="handshake failure - restarted after Hub connection test",
                    success=True
                )
                self.event_logger.log_repair("restart", mini_id, action.reason, True)
                return action
        except Exception as e:
            return RepairAction(
                action_type="restart",
                mini_id=mini_id,
                reason="handshake failure",
                success=False,
                error=str(e)
            )
    
    def _find_mini_info(self, mini_id: str) -> Optional[MiniInfo]:
        """Mini IDからMiniInfoを取得"""
        minis = load_cache()
        for m in minis:
            if m.id == mini_id:
                return m
        return None
    
    def get_repair_summary(self) -> Dict:
        """修復履歴のサマリーを取得"""
        total = len(self.repair_history)
        successful = sum(1 for a in self.repair_history if a.success)
        failed = total - successful
        
        by_type: Dict[str, int] = {}
        for action in self.repair_history:
            by_type[action.action_type] = by_type.get(action.action_type, 0) + 1
        
        return {
            "total_repairs": total,
            "successful": successful,
            "failed": failed,
            "by_type": by_type,
            "recent_actions": [
                {
                    "action_type": a.action_type,
                    "mini_id": a.mini_id,
                    "reason": a.reason,
                    "success": a.success
                }
                for a in self.repair_history[-10:]  # 直近10件
            ]
        }
    
    def repair_with_insights(self) -> List[RepairAction]:
        """Log & Healthによる追加修復（遅延悪化・エラー急増を検出）"""
        actions: List[RepairAction] = []
        
        # Mini統計を取得
        mini_stats = get_mini_stats()
        cluster_state = load_cluster_state()
        minis = cluster_state.get("minis", {})
        
        # 遅延悪化Miniを優先再起動
        for mini_id, stats_data in mini_stats.items():
            latency_avg = stats_data.get("latency_avg")
            if latency_avg and latency_avg > 2.0:  # 2秒以上の遅延
                mini_info = self._find_mini_info(mini_id)
                if mini_info:
                    launch_one(mini_info)
                    time.sleep(2)
                    action = RepairAction(
                        action_type="restart",
                        mini_id=mini_id,
                        reason=f"High latency detected ({latency_avg:.2f}s)",
                        success=True
                    )
                    self.event_logger.log_repair("restart", mini_id, action.reason, True)
                    actions.append(action)
        
        # エラー急増Miniを再起動
        for mini_id, stats_data in mini_stats.items():
            errors = stats_data.get("errors", 0)
            if errors >= 5:  # 5回以上のエラー
                mini_info = self._find_mini_info(mini_id)
                if mini_info:
                    launch_one(mini_info)
                    time.sleep(2)
                    action = RepairAction(
                        action_type="restart",
                        mini_id=mini_id,
                        reason=f"Error spike detected ({errors} errors)",
                        success=True
                    )
                    self.event_logger.log_repair("restart", mini_id, action.reason, True)
                    actions.append(action)
        
        return actions

