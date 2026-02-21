# nostall_cluster.py
from __future__ import annotations
import argparse

from cluster_manager.cluster_launcher import launch_all
from cluster_manager.cluster_status import print_status
from cluster_manager.auto_repair import AutoRepair
from cluster_manager.health_monitor import check_cluster_health
from cluster_manager.cluster_event import ClusterEventLogger
from cluster_manager.evolution_engine import EvolutionEngine
from cluster_manager.dashboard_cli import run_dashboard


def main():
    parser = argparse.ArgumentParser(description="NoStall Cluster Orchestrator (Phase 2)")
    parser.add_argument(
        "command",
        choices=["start", "status", "rescan", "repair", "health", "evolve", "watch", "dashboard", "test"],
        help="start: 起動, status: 状態確認, rescan: scripts再スキャン, repair: 自動修復, health: ヘルスチェック, evolve: 自動進化, watch: 常駐メンテナンス, dashboard: ダッシュボード表示, test: テスト実行",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=30,
        help="watchコマンドの実行間隔（秒）",
    )
    args = parser.parse_args()

    if args.command == "start":
        print("[cluster] launching all services from scripts/")
        launch_all(force_rescan=False)
        print("[cluster] launch requested. 少し待ってから status を確認してください。")

    elif args.command == "rescan":
        print("[cluster] rescanning scripts/ and updating cache")
        from cluster_manager.mini_scanner import scan_and_cache
        minis = scan_and_cache()
        print(f"[cluster] Found {len(minis)} services")

    elif args.command == "status":
        print_status()

    elif args.command == "health":
        print("[cluster] Checking cluster health...")
        health = check_cluster_health()
        print(f"\nHub: {'OK' if health.hub_ok else 'DOWN'}")
        print(f"Commander: {'OK' if health.commander_ok else 'DOWN'}")
        print(f"Minis: {len(health.minis)}")
        print(f"Issues: {len(health.issues)}")
        if health.issues:
            print("\nIssues found:")
            for issue in health.issues:
                print(f"  - {issue}")
        if health.depth_mismatches:
            print(f"\nDepth mismatches: {health.depth_mismatches}")
        if health.missing_required:
            print(f"\nMissing required: {health.missing_required}")

    elif args.command == "repair":
        print("[cluster] Running auto-repair (with Log & Health insights)...")
        repair_engine = AutoRepair()
        # 通常の修復
        actions = repair_engine.repair_all()
        # Log & Healthによる追加修復
        insight_actions = repair_engine.repair_with_insights()
        all_actions = actions + insight_actions
        
        if not all_actions:
            print("[cluster] No repairs needed - cluster is healthy!")
        else:
            print(f"\n[cluster] Performed {len(all_actions)} repair actions:")
            for action in all_actions:
                status = "✓" if action.success else "✗"
                print(f"  {status} {action.action_type}: {action.mini_id} - {action.reason}")
                if action.error:
                    print(f"    Error: {action.error}")
            
            summary = repair_engine.get_repair_summary()
            print(f"\n[cluster] Repair summary:")
            print(f"  Total: {summary['total_repairs']}")
            print(f"  Successful: {summary['successful']}")
            print(f"  Failed: {summary['failed']}")
            
            print("\n[cluster] Wait a few seconds, then check status with:")
            print("  python nostall_cluster.py status")

    elif args.command == "evolve":
        print("[cluster] Running evolution cycle...")
        print("=" * 60)
        
        # まずヘルスチェック
        print("[cluster] Step 1: Health check...")
        health = check_cluster_health()
        print(f"  Hub: {'OK' if health.hub_ok else 'DOWN'}")
        print(f"  Commander: {'OK' if health.commander_ok else 'DOWN'}")
        print(f"  Minis: {len(health.minis)}")
        print(f"  Issues: {len(health.issues)}")
        
        if not health.hub_ok:
            print("\n[cluster] ERROR: Hub is down. Cannot run evolution.")
            return
        
        # 進化エンジンを実行
        print("\n[cluster] Step 2: Evolution engine...")
        engine = EvolutionEngine()
        actions = engine.evolution_cycle()
        
        print("\n[cluster] Evolution completed!")
        print(f"  - Restarted minis: {len(actions['restarted'])}")
        if actions['restarted']:
            for mini_id in actions['restarted']:
                print(f"    • {mini_id}")
        
        print(f"  - Spawned minis: {len(actions['spawned'])}")
        if actions['spawned']:
            for mini_id in actions['spawned']:
                print(f"    • {mini_id}")
        
        print(f"  - Marked idle: {len(actions['marked_idle'])}")
        if actions['marked_idle']:
            for mini_id in actions['marked_idle']:
                print(f"    • {mini_id}")
        
        print("\n[cluster] Check status with:")
        print("  python nostall_cluster.py status")

    elif args.command == "watch":
        import time
        print(f"[cluster] NoStall Cluster auto-loop started (interval={args.interval}s)")
        print("[cluster] Press Ctrl+C to stop")
        print("=" * 60)
        
        try:
            cycle_count = 0
            while True:
                cycle_count += 1
                print(f"\n[watch] --- Cycle #{cycle_count} start ---")
                
                # 1. ヘルスチェック
                print("[watch] Step 1: Health check...")
                health = check_cluster_health()
                print(f"  Hub: {'OK' if health.hub_ok else 'DOWN'}")
                print(f"  Commander: {'OK' if health.commander_ok else 'DOWN'}")
                print(f"  Minis: {len(health.minis)}, Issues: {len(health.issues)}")
                
                if not health.hub_ok:
                    print("[watch] WARNING: Hub is down, skipping repair/evolve")
                    time.sleep(args.interval)
                    continue
                
                # 2. 自動修復（Log & Health統合版）
                print("[watch] Step 2: Auto-repair...")
                repair_engine = AutoRepair()
                repair_actions = repair_engine.repair_all()
                insight_actions = repair_engine.repair_with_insights()
                all_repair_actions = repair_actions + insight_actions
                if all_repair_actions:
                    print(f"  Performed {len(all_repair_actions)} repair actions")
                else:
                    print("  No repairs needed")
                
                # 3. 自動進化
                print("[watch] Step 3: Auto-evolution...")
                evolution_engine = EvolutionEngine()
                evolution_actions = evolution_engine.evolution_cycle()
                print(f"  Restarted: {len(evolution_actions['restarted'])}, Spawned: {len(evolution_actions['spawned'])}, Marked idle: {len(evolution_actions['marked_idle'])}")
                
                # 4. Shadow Commander キュー監視 + 自動同期
                print("[watch] Step 4: Shadow Commander sync...")
                try:
                    import requests
                    shadow_health = requests.get("http://127.0.0.1:8202/health", timeout=2)
                    if shadow_health.status_code == 200:
                        shadow_data = shadow_health.json()
                        queued = shadow_data.get("queued", 0)
                        commander_up = shadow_data.get("commander_up", False)
                        
                        if queued > 0 and commander_up:
                            # Commanderが復活していてキューがある → 自動同期
                            sync_result = requests.post("http://127.0.0.1:8202/shadow/sync", timeout=30)
                            if sync_result.status_code == 200:
                                sync_data = sync_result.json()
                                processed = sync_data.get("processed", 0)
                                print(f"  Synced {processed} queued requests")
                            else:
                                print(f"  Sync failed: {sync_result.status_code}")
                        elif queued > 0:
                            print(f"  {queued} requests queued (Commander down)")
                        else:
                            print("  No queued requests")
                    else:
                        print("  Shadow Commander not responding")
                except Exception as e:
                    print(f"  Shadow sync check failed: {e}")
                
                print(f"[watch] --- Cycle #{cycle_count} end ---")
                print(f"[watch] Next cycle in {args.interval} seconds...")
                time.sleep(args.interval)
                
        except KeyboardInterrupt:
            print("\n[watch] Stopped by user")
            print(f"[watch] Completed {cycle_count} cycles")

    elif args.command == "dashboard":
        run_dashboard()

    elif args.command == "test":
        import requests
        import json
        print("[cluster] Running cluster tests...")
        try:
            r = requests.get("http://127.0.0.1:8308/run_tests", timeout=5)
            if r.status_code == 200:
                data = r.json()
                print(f"\n[cluster] Test Results:")
                print(f"  Overall: {'✓ OK' if data.get('overall_ok') else '✗ FAILED'}")
                print(f"\n  Details:")
                for name, result in data.get("results", {}).items():
                    status = "✓" if result.get("ok") else "✗"
                    latency = result.get("latency_ms", "N/A")
                    error = result.get("error")
                    print(f"    {status} {name:15s} latency={latency:>6s}ms", end="")
                    if error:
                        print(f" error={error}")
                    else:
                        print()
            else:
                print(f"[cluster] ERROR: Test Runner Mini returned status {r.status_code}")
        except requests.exceptions.ConnectionError:
            print("[cluster] ERROR: Test Runner Mini is not running (port 8308)")
            print("[cluster] Start it with: python nostall_cluster.py start")
        except Exception as e:
            print(f"[cluster] ERROR: {e}")


if __name__ == "__main__":
    main()

