"""
auto_daemon.py

AutoTuner Daemon - 自動進化モード
30〜60秒ごとに metrics.jsonl を読み取り、
Mini のスコアを計算して routing_profiles.json を自動更新する常駐プロセス
淘汰ルールを適用して、弱いMiniを自動的に淘汰・入れ替え
"""
import time
import argparse
import json
import sys
from pathlib import Path
from typing import Dict, Any

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from .mini_autotuner import load_metrics, calc_stats, compute_scores, METRICS_FILE
from .score_functions import score_clarify, score_commit, ROLE_SCORERS
from .profile_writer import normalize_scores, update_routing_profiles
from .eviction import EvictionTracker, evaluate_evictions, load_autotuner_config
from no_stall_ai.no_stall.mini_manager import MiniManager
import subprocess
import shutil


def daemon_loop(interval: int = 60):
    """
    デーモンループ：定期的にメトリクスを読み取り、スコアを計算して profile を更新
    淘汰ルールを適用して、弱いMiniを自動的に淘汰・入れ替え
    
    Parameters
    ----------
    interval : int
        チェック間隔（秒）
    """
    print("=" * 80)
    print("NoStall AutoTuner Daemon - Auto Evolution Mode")
    print("=" * 80)
    print(f"Check interval: {interval} seconds")
    
    # 設定ファイルを読み込み
    config = load_autotuner_config()
    
    # 設定を表示
    print("\n[Configuration]")
    print(f"  Eviction enabled: {config.get('eviction_enabled', True)}")
    print(f"  Soft-kill only: {config.get('soft_kill_only', False)}")
    print(f"  Allow respawn: {config.get('allow_respawn', True)}")
    print(f"  Score thresholds: soft={config['score']['soft_kill']}, hard={config['score']['hard_kill']}")
    print(f"  Fail rate threshold: {config.get('fail_rate', 0.4)}")
    print(f"  Latency limit: {config.get('latency_ms', 1000)}ms")
    
    if not config.get("eviction_enabled", True):
        print("\n[WARNING] Eviction is DISABLED - Mini evolution will be monitored only")
    elif config.get("soft_kill_only", False):
        print("\n[INFO] Soft-kill only mode - Hard-kill and respawn are disabled")
    elif not config.get("allow_respawn", True):
        print("\n[INFO] Respawn disabled - Hard-kill will stop Mini but not generate new ones")
    
    print("\nPress Ctrl+C to stop")
    print("=" * 80)
    print()
    
    cycle_count = 0
    tracker = EvictionTracker()
    mm = MiniManager()
    
    try:
        while True:
            cycle_count += 1
            print(f"\n[Cycle {cycle_count}] Checking metrics...")
            
            try:
                # メトリクスを読み込む
                metrics = load_metrics(METRICS_FILE, limit=2000)
                
                if len(metrics) == 0:
                    print("[AutoDaemon] No metrics yet… waiting.")
                    time.sleep(interval)
                    continue
                
                print(f"[AutoDaemon] Loaded {len(metrics)} metrics")
                
                # 統計情報を計算（ロール別）
                stats_by_role = calc_stats(metrics)
                
                if not stats_by_role:
                    print("[AutoDaemon] No mini statistics found in metrics.")
                    time.sleep(interval)
                    continue
                
                # ロール別にスコア計算
                role_scores = {}
                role_weights = {}
                all_eviction_actions = {}
                all_evicted_weights = {}
                
                for role, role_stats in stats_by_role.items():
                    # depth別のrole（clarify_depth0, clarify_depth1, clarify_depth3）の場合は
                    # 基本のclarifyスコア関数を使用
                    base_role = role.split("_depth")[0] if "_depth" in role else role
                    scorer = ROLE_SCORERS.get(base_role)
                    if not scorer:
                        print(f"[AutoDaemon] No scorer for role: {role} (base: {base_role}), skipping")
                        continue
                    
                    # スコア計算
                    role_scores[role] = compute_scores(role_stats, scorer)
                    
                    if not role_scores[role]:
                        print(f"[AutoDaemon] No scores computed for role: {role}")
                        continue
                    
                    # 淘汰チェック（ロール単位）
                    print(f"[AutoDaemon] Evaluating evictions for role: {role}")
                    eviction_actions, evicted_weights = evaluate_evictions(
                        {role: role_scores[role]},
                        {role: role_stats},
                        metrics,
                        tracker,
                        config
                    )
                    
                    # 淘汰アクションをマージ
                    all_eviction_actions.update(eviction_actions)
                    all_evicted_weights.update(evicted_weights)
                    
                    # 正規化（淘汰されたMiniは除外）
                    active_scores = {
                        k: v for k, v in role_scores[role].items()
                        if eviction_actions.get(k, "none") == "none"
                    }
                    
                    if active_scores:
                        role_weights[role] = normalize_scores(active_scores)
                        # 淘汰されたMiniのweightを0に設定
                        for mini_id in evicted_weights:
                            if mini_id in role_scores[role]:
                                role_weights[role][mini_id] = 0.0
                    else:
                        # 全て淘汰された場合は空のweight辞書
                        role_weights[role] = {}
                
                if not role_weights:
                    print("[AutoDaemon] No weights computed.")
                    time.sleep(interval)
                    continue
                
                # 淘汰チェック結果を統合
                eviction_actions = all_eviction_actions
                evicted_weights = all_evicted_weights
                
                # 淘汰が無効化されている場合のログ
                if not config.get("eviction_enabled", True):
                    print("[AutoDaemon] Eviction disabled - monitoring only (no actions taken)")
                
                # 淘汰アクションを実行（設定に応じて制御）
                hard_killed = []
                soft_killed = []
                delete_respawn = []
                
                # 淘汰が無効化されている場合はスキップ
                if not config.get("eviction_enabled", True):
                    print("[AutoDaemon] Eviction disabled - skipping action execution")
                else:
                    for mini_id, action in eviction_actions.items():
                        if action == "soft_kill":
                            soft_killed.append(mini_id)
                            print(f"[Eviction] Soft-Kill: {mini_id} (weight → 0.0)")
                        elif action == "hard_kill":
                            # soft_kill_onlyモードの場合はスキップ
                            if config.get("soft_kill_only", False):
                                print(f"[Eviction] Hard-Kill skipped (soft_kill_only mode): {mini_id}")
                                continue
                            
                            hard_killed.append(mini_id)
                            print(f"[Eviction] Hard-Kill: {mini_id} (stopping Mini)")
                            # Mini Managerで停止
                            try:
                                mm.stop_single(mini_id)
                            except Exception as e:
                                print(f"[WARNING] Failed to stop {mini_id}: {e}")
                        elif action == "delete_respawn":
                            # soft_kill_onlyモードまたはallow_respawnが無効の場合はスキップ
                            if config.get("soft_kill_only", False):
                                print(f"[Eviction] Delete & Respawn skipped (soft_kill_only mode): {mini_id}")
                                continue
                            
                            if not config.get("allow_respawn", True):
                                print(f"[Eviction] Delete & Respawn skipped (allow_respawn disabled): {mini_id}")
                                continue
                            
                            delete_respawn.append(mini_id)
                            print(f"[Eviction] Delete & Respawn: {mini_id} (deleting and generating mutation)")
                            
                            # Miniを停止
                            try:
                                mm.stop_single(mini_id)
                            except Exception as e:
                                print(f"[WARNING] Failed to stop {mini_id} before deletion: {e}")
                            
                            # Miniフォルダを削除
                            mini_dir = BASE / "no_stall_ai" / "no_stall" / "minis" / mini_id
                            if mini_dir.exists():
                                try:
                                    shutil.rmtree(mini_dir)
                                    print(f"[Eviction] Deleted Mini directory: {mini_dir}")
                                except Exception as e:
                                    print(f"[WARNING] Failed to delete {mini_dir}: {e}")
                            
                            # 突然変異モードで新Mini生成
                            # mini_idからmini_typeを推測（mini_clarify_* または mini_commit_*）
                            mini_type = None
                            if mini_id.startswith("mini_clarify_"):
                                mini_type = "clarify"
                            elif mini_id.startswith("mini_commit_"):
                                mini_type = "commit"
                            
                            if mini_type:
                                try:
                                    script_path = BASE / "scripts" / "generate_mini_profiles.py"
                                    result = subprocess.run(
                                        [sys.executable, str(script_path), "--mutation", mini_type, "--count", "1"],
                                        cwd=str(BASE),
                                        capture_output=True,
                                        text=True,
                                        timeout=30
                                    )
                                    if result.returncode == 0:
                                        print(f"[Eviction] Generated new mutation Mini for {mini_type}")
                                        # Mini Managerを再スキャンして新しいMiniを認識
                                        mm._scan_minis()
                                        # 新しいMiniを起動
                                        mm.assign_ports()
                                        # 新しいMiniを起動（start_allのロジックを部分的に実行）
                                        new_mini_info = mm.minis.get(mini_id)
                                        if new_mini_info:
                                            # 実際には新しいIDが生成されているので、最新のMiniを探す
                                            # ここでは簡略化のため、次回のサイクルで自動的に認識される
                                            print(f"[Eviction] New Mini will be started in next cycle")
                                    else:
                                        print(f"[WARNING] Failed to generate mutation: {result.stderr}")
                                except Exception as e:
                                    print(f"[WARNING] Failed to generate mutation Mini: {e}")
                            else:
                                print(f"[WARNING] Could not determine mini_type from {mini_id}")
                
                # profile更新（ロール別ネスト構造）
                print("[AutoDaemon] Updating routing profiles...")
                update_routing_profiles(role_weights)
                
                print("\n[AutoDaemon] Weights updated (by role):")
                print(json.dumps(role_weights, indent=2, ensure_ascii=False))
                
                if soft_killed or hard_killed or delete_respawn:
                    print("\n[Eviction Summary]")
                    if soft_killed:
                        print(f"  Soft-Killed: {', '.join(soft_killed)}")
                    if hard_killed:
                        print(f"  Hard-Killed: {', '.join(hard_killed)}")
                    if delete_respawn:
                        print(f"  Delete & Respawn: {', '.join(delete_respawn)}")
                
                print(f"\n[AutoDaemon] Cycle {cycle_count} completed. Next check in {interval}s...")
                
            except KeyboardInterrupt:
                raise
            except Exception as e:
                print(f"[AutoDaemon] Error in cycle {cycle_count}: {e}")
                import traceback
                traceback.print_exc()
            
            # 次のチェックへ
            time.sleep(interval)
    
    except KeyboardInterrupt:
        print("\n" + "=" * 80)
        print("AutoTuner Daemon stopped by user")
        print("=" * 80)
        print(f"Total cycles: {cycle_count}")
        print()


def main():
    """メイン処理"""
    parser = argparse.ArgumentParser(
        description="NoStall AutoTuner Daemon - Auto Evolution Mode"
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="Check interval in seconds (default: 60)"
    )
    
    args = parser.parse_args()
    
    daemon_loop(interval=args.interval)


if __name__ == "__main__":
    main()

