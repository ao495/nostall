# cluster_manager/evolution_engine.py
"""
evolution_engine.py
負荷・遅延・エラー率から Mini を「増やす / 減らす / 置換」する本体
"""
from __future__ import annotations
import json
import time
import shutil
from pathlib import Path
from typing import Dict, List, Optional

from .memory_manager import (
    load_cluster_state, log_mini_status, log_usage,
    get_mini_stats, increment_mini_usage, increment_mini_restart_count,
    get_mini_usage_rate, update_mini_in_state
)
from .mini_scanner import MiniInfo, load_cache, scan_and_cache
from .cluster_launcher import launch_one
from .cluster_event import ClusterEventLogger
from .health_monitor import check_cluster_health

ROOT_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT_DIR / "scripts"


class EvolutionEngine:
    """進化エンジン - Miniの自動増減・置換を管理"""
    
    def __init__(self):
        self.event_logger = ClusterEventLogger()
        self.max_clarify_minis = 5  # Clarify Miniの最大数
        self.max_commit_minis = 10  # Commit Miniの最大数
    
    def spawn_new_mini(self, role: str, base_mini_id: Optional[str] = None) -> Optional[str]:
        """Miniの自動増殖"""
        log_usage("spawn_request", mini_id=role, details={"base_mini_id": base_mini_id})
        
        # 元となるPS1ファイルを探す
        if base_mini_id:
            # 既存のMiniをベースにする
            minis = load_cache()
            base_mini = None
            for m in minis:
                if m.id == base_mini_id:
                    base_mini = m
                    break
            if not base_mini:
                return None
            base_script = ROOT_DIR / base_mini.script
        else:
            # ロールに基づいてスクリプトを探す
            ps1_files = list(SCRIPTS_DIR.glob(f"run_mini_{role}*.ps1"))
            if not ps1_files:
                # 別の命名規則を試す
                ps1_files = list(SCRIPTS_DIR.glob(f"run_{role}*.ps1"))
            if not ps1_files:
                return None
            base_script = ps1_files[0]
        
        if not base_script.exists():
            return None
        
        # 新しいIDを生成
        new_id = f"{role}_{int(time.time())}"
        new_script = SCRIPTS_DIR / f"run_mini_{new_id}.ps1"
        
        # スクリプトをコピーして編集
        content = base_script.read_text(encoding="utf-8")
        
        # MINI_IDとMINI_PORTを置換
        old_stem = base_script.stem
        content = content.replace(f'$env:MINI_ID = "{old_stem}"', f'$env:MINI_ID = "{new_id}"')
        content = content.replace(f'$env:MINI_ID = "{base_mini_id}"', f'$env:MINI_ID = "{new_id}"')
        
        # ポート番号を自動インクリメント（簡易版）
        # 実際の実装では、利用可能なポートを探す必要がある
        if "MINI_PORT" in content:
            # ポート番号を抽出して+1する（簡易実装）
            import re
            port_match = re.search(r'MINI_PORT\s*=\s*"(\d+)"', content)
            if port_match:
                old_port = int(port_match.group(1))
                new_port = old_port + 1
                content = re.sub(r'MINI_PORT\s*=\s*"\d+"', f'MINI_PORT = "{new_port}"', content)
        
        new_script.write_text(content, encoding="utf-8")
        
        # 新しいMiniInfoを作成
        new_mini = MiniInfo(
            id=new_id,
            role=role,
            script=f"scripts/{new_script.name}",
            priority=40 if role == "clarify" else 50 if role == "commit" else 60
        )
        
        # 起動
        launch_one(new_mini)
        time.sleep(2)  # 起動待機
        
        # キャッシュを更新
        scan_and_cache()
        
        # イベントログ
        self.event_logger.log_event(
            event_type="evolution",
            action="spawn",
            reason=f"Spawned new {role}: {new_id}",
            success=True,
            mini_id=new_id,
            details={"base_mini_id": base_mini_id}
        )
        
        log_usage("spawn_success", mini_id=new_id)
        
        return new_id
    
    def evaluate_mini(self, mini_id: str, mini_data: Dict, health_data: Optional[Dict] = None):
        """進化判定ロジック（負荷 / エラー / 遅延など）"""
        role = mini_data.get("role", "unknown")
        stats = get_mini_stats(mini_id)
        
        latency = stats.get("latency_avg")
        errors = stats.get("errors", 0)
        usage = stats.get("usage", 0)
        restart_count = stats.get("restart_count", 0)
        
        actions_taken = []
        
        # 1) エラーが多い → 再起動
        if errors >= 3:
            from .auto_repair import AutoRepair
            from .health_monitor import MiniHealth
            repair_engine = AutoRepair()
            # MiniHealthオブジェクトを作成（簡易版）
            mini_health = MiniHealth(
                mini_id=mini_id,
                role=role,
                port=None,
                status="error",
                last_seen=None,
                delay_sec=0.0
            )
            repair_action = repair_engine.repair_error_mini(mini_id, mini_health)
            if repair_action and repair_action.success:
                increment_mini_restart_count(mini_id)
                actions_taken.append("restarted_due_to_errors")
                self.event_logger.log_event(
                    event_type="repair",
                    action="restart",
                    reason=f"{mini_id} restarted due to errors (count={errors})",
                    success=True,
                    mini_id=mini_id
                )
        
        # 2) Clarifyの遅延が大きい → 増殖
        if role == "clarify" and latency and latency > 1.0:
            # 既存のClarify Mini数を確認
            minis = load_cache()
            clarify_count = sum(1 for m in minis if m.role == "clarify")
            
            if clarify_count < self.max_clarify_minis:
                spawned = self.spawn_new_mini("clarify", base_mini_id=mini_id)
                if spawned:
                    actions_taken.append("spawned_clarify_due_to_latency")
                    self.event_logger.log_event(
                        event_type="evolution",
                        action="spawn",
                        reason=f"Auto-scaled clarify due to latency ({latency:.2f}s)",
                        success=True,
                        mini_id=spawned,
                        details={"trigger_mini_id": mini_id, "latency": latency}
                    )
        
        # Log & Healthを使った進化判断（遅延トレンド検出）
        if latency and latency > 1.5:  # 1.5秒以上の遅延
            minis = load_cache()
            role_count = sum(1 for m in minis if m.role == role)
            max_count = self.max_clarify_minis if role == "clarify" else self.max_commit_minis if role == "commit" else 10
            
            if role_count < max_count:
                spawned = self.spawn_new_mini(role, base_mini_id=mini_id)
                if spawned:
                    actions_taken.append(f"spawned_{role}_due_to_latency_trend")
                    self.event_logger.log_event(
                        event_type="evolution",
                        action="spawn",
                        reason=f"Auto-scaled {role} due to latency trend ({latency:.2f}s)",
                        success=True,
                        mini_id=spawned
                    )
        
        # 3) Commit Miniのエラー率が高い → 増殖して負荷分散
        if role == "commit" and errors >= 2:
            minis = load_cache()
            commit_count = sum(1 for m in minis if m.role == "commit")
            
            if commit_count < self.max_commit_minis:
                spawned = self.spawn_new_mini("commit", base_mini_id=mini_id)
                if spawned:
                    actions_taken.append("spawned_commit_due_to_errors")
        
        # エラー急増Mini → 安全のため再起動＋クローン置換（既に再起動済みの場合はクローンのみ）
        if errors >= 5 and "restarted_due_to_errors" not in actions_taken:
            # 再起動は既に実行済みなので、クローンのみ生成
            minis = load_cache()
            role_count = sum(1 for m in minis if m.role == role)
            max_count = self.max_clarify_minis if role == "clarify" else self.max_commit_minis if role == "commit" else 10
            
            if role_count < max_count:
                spawned = self.spawn_new_mini(role, base_mini_id=mini_id)
                if spawned:
                    actions_taken.append(f"spawned_{role}_clone_after_error")
                    self.event_logger.log_event(
                        event_type="evolution",
                        action="spawn",
                        reason=f"Spawned {role} clone after error spike (errors={errors})",
                        success=True,
                        mini_id=spawned
                    )
        
        # 4) 使用頻度が極端に低い → 停止候補（マーキングのみ）
        usage_rate = get_mini_usage_rate(mini_id, time_window_seconds=3600)
        if usage_rate < 0.05 and role in ["clarify", "commit"]:
            self.event_logger.log_event(
                event_type="evolution",
                action="idle_marked",
                reason=f"{mini_id} is idle (usage_rate={usage_rate:.2%})",
                success=True,
                mini_id=mini_id,
                details={"usage_rate": usage_rate}
            )
            actions_taken.append("marked_as_idle")
        
        return actions_taken
    
    def evolution_cycle(self) -> Dict:
        """進化エンジンのメインループ"""
        print("[evolution] Starting evolution cycle...")
        
        # まずヘルスチェックで最新状態を取得
        health = check_cluster_health()
        
        # クラスタ状態を更新
        cluster_state = {
            "timestamp": time.time(),
            "hub_ok": health.hub_ok,
            "commander_ok": health.commander_ok,
            "minis": {}
        }
        
        # Miniごとに評価
        actions_summary = {
            "restarted": [],
            "spawned": [],
            "marked_idle": []
        }
        
        for mini_id, mini_health in health.minis.items():
            mini_data = {
                "role": mini_health.role,
                "status": mini_health.status,
                "health_score": mini_health.health_score,
                "delay_sec": mini_health.delay_sec
            }
            
            # 状態を記録
            log_mini_status(
                mini_id=mini_id,
                role=mini_health.role,
                status=mini_health.status,
                latency=mini_health.delay_sec if mini_health.delay_sec > 0 else None
            )
            
            # 進化判定
            actions = self.evaluate_mini(mini_id, mini_data, {"health": mini_health})
            
            if "restarted_due_to_errors" in actions:
                actions_summary["restarted"].append(mini_id)
            if "spawned_clarify_due_to_latency" in actions or "spawned_commit_due_to_errors" in actions:
                actions_summary["spawned"].append(mini_id)
            if "marked_as_idle" in actions:
                actions_summary["marked_idle"].append(mini_id)
            
            cluster_state["minis"][mini_id] = mini_data
        
        # クラスタ状態を保存
        from .memory_manager import update_cluster_state
        update_cluster_state(cluster_state)
        
        # イベントログ
        self.event_logger.log_event(
            event_type="evolution",
            action="cycle_completed",
            reason=f"Evolution cycle completed: {len(actions_summary['restarted'])} restarted, {len(actions_summary['spawned'])} spawned",
            success=True,
            details=actions_summary
        )
        
        print(f"[evolution] Evolution cycle completed:")
        print(f"  - Restarted: {len(actions_summary['restarted'])}")
        print(f"  - Spawned: {len(actions_summary['spawned'])}")
        print(f"  - Marked idle: {len(actions_summary['marked_idle'])}")
        
        return actions_summary


def evolution_cycle():
    """進化エンジンのメインループ（簡易関数版）"""
    engine = EvolutionEngine()
    return engine.evolution_cycle()

