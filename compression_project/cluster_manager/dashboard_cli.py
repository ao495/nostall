# cluster_manager/dashboard_cli.py
"""
dashboard_cli.py
進化＆状態の見える化 - クラスタ状態の簡易ダッシュボード
"""
from __future__ import annotations
from datetime import datetime
from typing import Dict, Optional

from .memory_manager import load_cluster_state, get_mini_stats, get_mini_usage_rate
from .health_monitor import check_cluster_health
from .mini_scanner import load_cache
from pathlib import Path
import json


def format_ts(ts: Optional[float]) -> str:
    """タイムスタンプをフォーマット"""
    if not ts:
        return "-"
    try:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return "-"


def load_health_summary() -> Optional[Dict]:
    """Health Miniのサマリーを読み込む"""
    from .mini_scanner import ROOT_DIR
    health_json = ROOT_DIR / ".nostall" / "health" / "cluster_health_latest.json"
    if not health_json.exists():
        return None
    try:
        return json.loads(health_json.read_text(encoding="utf-8"))
    except Exception:
        return None


def load_log_summary() -> Optional[Dict]:
    """Log Curator Miniのサマリーを読み込む"""
    from .mini_scanner import ROOT_DIR
    log_json = ROOT_DIR / ".nostall" / "log_curator" / "summary_latest.json"
    if not log_json.exists():
        return None
    try:
        return json.loads(log_json.read_text(encoding="utf-8"))
    except Exception:
        return None


def run_dashboard():
    """クラスタ状態の簡易ダッシュボード（1ショット表示）"""
    print("=" * 70)
    print("NoStall Cluster Dashboard")
    print("=" * 70)
    
    # 最新状態に更新
    print("\n[Health Check]")
    health = check_cluster_health()
    print(f"  Hub: {'✓ OK' if health.hub_ok else '✗ DOWN'}")
    print(f"  Commander: {'✓ OK' if health.commander_ok else '✗ DOWN'}")
    print(f"  Total Minis: {len(health.minis)}")
    print(f"  Issues: {len(health.issues)}")
    if health.issues:
        print("  Issues found:")
        for issue in health.issues[:5]:  # 最大5件表示
            print(f"    - {issue}")
        if len(health.issues) > 5:
            print(f"    ... and {len(health.issues) - 5} more")
    
    # Health Miniのサマリーを表示
    health_summary = load_health_summary()
    if health_summary:
        print("\n[Cluster Health Score]")
        score = health_summary.get("score", 0)
        up = health_summary.get("up", 0)
        down = health_summary.get("down", 0)
        slow = health_summary.get("slow_over_1s", 0)
        error_minis = health_summary.get("error_minis", 0)
        
        # スコアに応じた表示
        if score >= 90:
            score_icon = "✓"
        elif score >= 70:
            score_icon = "⚠"
        else:
            score_icon = "✗"
        
        print(f"  {score_icon} Health Score: {score}/100")
        print(f"    Up: {up}, Down: {down}, Slow (>1s): {slow}, Error Minis: {error_minis}")
    
    # Log Curator統合
    log_summary = load_log_summary()
    if log_summary:
        print("\n[Recent Errors (from Log Curator)]")
        errors_by_mini = log_summary.get("minis", {}).get("errors_by_mini", {})
        if errors_by_mini:
            for mini_id, error_count in sorted(errors_by_mini.items(), key=lambda x: x[1], reverse=True)[:5]:
                print(f"  - {mini_id}: {error_count} errors")
        else:
            print("  No errors recorded")
    
    # スクリプト側
    print("\n[Scripts / Launch Config]")
    minis_cfg = load_cache()
    if not minis_cfg:
        print("  No scripts found. Run 'python nostall_cluster.py rescan' first.")
    else:
        for m in minis_cfg:
            print(f"  - {m.role:10s} {m.id:25s} script={m.script}")
    
    # 状態・統計
    print("\n[Mini Stats]")
    state = load_cluster_state()
    minis = state.get("minis", {})
    
    if not minis:
        print("  No mini stats available yet.")
    else:
        for mini_id, meta in minis.items():
            role = meta.get("role", "?")
            latency = meta.get("latency_avg")
            errors = meta.get("errors", 0)
            usage = meta.get("usage", 0)
            last_seen_ts = meta.get("last_seen")
            last_seen = format_ts(last_seen_ts)
            
            # 使用率を計算
            usage_rate = get_mini_usage_rate(mini_id, time_window_seconds=3600)
            usage_pct = f"{usage_rate:.1%}" if usage_rate > 0 else "-"
            
            # ヘルス状態を取得
            health_status = "?"
            if mini_id in health.minis:
                health_status = health.minis[mini_id].status
            
            latency_str = f"{latency:.2f}" if latency else "-"
            
            print(
                f"  - {mini_id:20s} "
                f"role={role:10s} "
                f"health={health_status:8s} "
                f"lat={latency_str:>6s} "
                f"err={errors:<2d} "
                f"usage={usage_pct:>5s} "
                f"last={last_seen}"
            )
    
    # サマリー
    print("\n[Summary]")
    print(f"  Total Minis: {len(minis)}")
    
    clarify_count = sum(1 for m in minis.values() if m.get("role") == "clarify")
    commit_count = sum(1 for m in minis.values() if m.get("role") == "commit")
    projectmap_count = sum(1 for m in minis.values() if m.get("role") == "projectmap")
    
    print(f"  Clarify: {clarify_count}")
    print(f"  Commit: {commit_count}")
    print(f"  ProjectMap: {projectmap_count}")
    
    # エラー統計
    total_errors = sum(m.get("errors", 0) for m in minis.values())
    if total_errors > 0:
        print(f"\n  Total Errors: {total_errors}")
        error_minis = [(mid, m.get("errors", 0)) for mid, m in minis.items() if m.get("errors", 0) > 0]
        if error_minis:
            print("  Minis with errors:")
            for mid, err_count in sorted(error_minis, key=lambda x: x[1], reverse=True)[:5]:
                print(f"    - {mid}: {err_count} errors")
    
    # 使用率統計
    active_minis = sum(1 for mid in minis.keys() if get_mini_usage_rate(mid, time_window_seconds=3600) > 0.05)
    idle_minis = len(minis) - active_minis
    if len(minis) > 0:
        print(f"\n  Active Minis: {active_minis}")
        print(f"  Idle Minis: {idle_minis}")
    
    print("=" * 70)

