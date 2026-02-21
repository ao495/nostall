# cluster_manager/health_monitor.py
"""
health_monitor.py
Auto-Checkerを簡易化した内部判定器
Miniごとのスコアや状態を返す
"""
from __future__ import annotations
import time
import socket
import requests
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta

HUB_API_URL = "http://127.0.0.1:8100"
COMMANDER_API_URL = "http://127.0.0.1:8200"


@dataclass
class MiniHealth:
    mini_id: str
    role: str
    port: Optional[int]
    status: str  # healthy, stale, error, missing
    last_seen: Optional[datetime]
    delay_sec: float
    depth: Optional[int] = None
    error_count: int = 0
    health_score: float = 1.0  # 0.0-1.0


@dataclass
class ClusterHealth:
    hub_ok: bool
    commander_ok: bool
    minis: Dict[str, MiniHealth]
    issues: List[str]
    depth_mismatches: List[str]  # depth不整合のMini ID
    missing_required: List[str]  # 必須だが見つからないMini


def is_port_open(port: int, timeout: float = 0.3) -> bool:
    """ポートが開いているか確認"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def get_hub_minis() -> Dict:
    """HubからMini一覧を取得"""
    try:
        r = requests.get(f"{HUB_API_URL}/api/minis/list", timeout=2)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return {}


def get_commander_minis_status() -> Dict:
    """CommanderからMiniステータスを取得"""
    try:
        r = requests.get(f"{COMMANDER_API_URL}/commander/minis/status", timeout=2)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return {}


def check_mini_health(mini_id: str, mini_info: Dict, commander_status: Dict) -> MiniHealth:
    """1つのMiniのヘルス状態をチェック"""
    role = mini_info.get("role", "unknown")
    port = mini_info.get("port")
    status_str = mini_info.get("status", "unknown")
    last_seen_str = mini_info.get("last_seen")
    delay_sec = mini_info.get("delay_sec", 0.0)
    depth = mini_info.get("depth")
    
    # last_seenをdatetimeに変換
    last_seen = None
    if last_seen_str:
        try:
            if isinstance(last_seen_str, str):
                last_seen = datetime.fromisoformat(last_seen_str.replace("Z", "+00:00"))
            elif isinstance(last_seen_str, datetime):
                last_seen = last_seen_str
        except Exception:
            pass
    
    # ポートチェック
    port_ok = False
    if port:
        port_ok = is_port_open(port)
    
    # ステータス判定
    health_status = "healthy"
    health_score = 1.0
    
    if status_str == "error":
        health_status = "error"
        health_score = 0.0
    elif status_str == "stale":
        health_status = "stale"
        health_score = 0.3
    elif not port_ok and port:
        health_status = "error"
        health_score = 0.0
    elif delay_sec > 5.0:
        health_status = "stale"
        health_score = 0.5
    
    # Commander側のステータスも確認
    commander_minis = commander_status.get("minis", [])
    commander_mini = None
    for cm in commander_minis:
        if cm.get("mini_id") == mini_id:
            commander_mini = cm
            break
    
    if commander_mini:
        cmd_status = commander_mini.get("status", "unknown")
        if cmd_status == "error":
            health_status = "error"
            health_score = 0.0
        elif cmd_status == "unavailable":
            health_status = "stale"
            health_score = 0.3
    
    return MiniHealth(
        mini_id=mini_id,
        role=role,
        port=port,
        status=health_status,
        last_seen=last_seen,
        delay_sec=delay_sec,
        depth=depth,
        health_score=health_score
    )


def check_cluster_health() -> ClusterHealth:
    """クラスタ全体のヘルス状態をチェック"""
    hub_ok = is_port_open(8100)
    commander_ok = is_port_open(8200)
    
    hub_info = get_hub_minis() if hub_ok else {}
    commander_status = get_commander_minis_status() if commander_ok else {}
    
    minis_dict = hub_info.get("minis", {}) if hub_info.get("status") == "ok" else {}
    
    minis: Dict[str, MiniHealth] = {}
    issues: List[str] = []
    depth_mismatches: List[str] = []
    missing_required: List[str] = []
    
    # Hubに登録されているMiniをチェック
    for mini_id, mini_info in minis_dict.items():
        health = check_mini_health(mini_id, mini_info, commander_status)
        minis[mini_id] = health
        
        if health.status == "error":
            issues.append(f"{mini_id}: error state")
        elif health.status == "stale":
            issues.append(f"{mini_id}: stale state (delay={health.delay_sec:.1f}s)")
    
    # Commander側でdepth 0のClarifyが必要かチェック
    if commander_ok:
        commander_minis = commander_status.get("minis", [])
        clarify_depth0_found = False
        for cm in commander_minis:
            if cm.get("role") == "clarify" and cm.get("depth") == 0:
                clarify_depth0_found = True
                break
        
        # Hub側でdepth 0のClarifyを探す
        hub_clarify_depth0 = None
        for mini_id, mini_info in minis_dict.items():
            if mini_info.get("role") == "clarify" and mini_info.get("depth") == 0:
                hub_clarify_depth0 = mini_id
                break
        
        if not clarify_depth0_found and not hub_clarify_depth0:
            missing_required.append("clarify_depth_0")
            issues.append("Missing required: Clarify Mini with depth 0")
    
    # depth不整合チェック（CommanderとHubで不一致）
    if commander_ok and hub_ok:
        for cm in commander_status.get("minis", []):
            cm_id = cm.get("mini_id")
            cm_depth = cm.get("depth")
            hub_mini = minis_dict.get(cm_id)
            if hub_mini:
                hub_depth = hub_mini.get("depth")
                if cm_depth != hub_depth:
                    depth_mismatches.append(cm_id)
                    issues.append(f"{cm_id}: depth mismatch (Commander={cm_depth}, Hub={hub_depth})")
    
    return ClusterHealth(
        hub_ok=hub_ok,
        commander_ok=commander_ok,
        minis=minis,
        issues=issues,
        depth_mismatches=depth_mismatches,
        missing_required=missing_required
    )

