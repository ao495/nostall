#!/usr/bin/env python3
"""
Phase 1 運用確認スクリプト

各機能の動作確認を自動化
"""
from __future__ import annotations

import sys
import time
from pathlib import Path
from datetime import datetime, timezone, timedelta

# プロジェクトルートを追加
project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from no_stall.factory.factory_hub import FactoryHub
from no_stall.factory.scheduler import FactoryScheduler


def print_step(step_num: int, description: str):
    """ステップ表示"""
    print(f"\n{'='*60}")
    print(f"Step {step_num}: {description}")
    print(f"{'='*60}")


def check_result(result: dict, success_key: str = "status", success_value: str = "ok"):
    """結果確認"""
    if result.get(success_key) == success_value:
        print(f"✅ Success: {result.get(success_key)}")
        return True
    else:
        print(f"❌ Failed: {result.get(success_key)}")
        print(f"   Message: {result.get('message', 'N/A')}")
        return False


def main():
    """メイン実行"""
    print("="*60)
    print("Phase 1 運用確認スクリプト")
    print("="*60)
    print(f"実行開始: {datetime.now(timezone.utc).isoformat()}")
    
    # FactoryHub初期化
    print_step(1, "FactoryHub 初期化")
    try:
        factory_hub = FactoryHub(base_dir=str(project_root))
        print("✅ FactoryHub initialized")
    except Exception as e:
        print(f"❌ Failed to initialize FactoryHub: {e}")
        return 1
    
    # Step 2: LoopHeal 手動実行
    print_step(2, "LoopHeal 手動実行")
    try:
        result = factory_hub.run_loop_heal(max_iterations=1, skip_tests=True)
        if check_result(result, "status", "completed"):
            print(f"   Success Rate: {result.get('success_rate', 0):.1f}%")
            print(f"   Iterations: {result.get('iterations', 0)}")
    except Exception as e:
        print(f"❌ LoopHeal failed: {e}")
    
    # Step 3: BatchOptimizer 状態確認
    print_step(3, "BatchOptimizer 状態確認")
    try:
        status = factory_hub.get_optimizer_status()
        if check_result(status):
            optimizer = status.get("optimizer", {})
            print(f"   Batch Size: {optimizer.get('batch_size', 'N/A')}")
            print(f"   Interval: {optimizer.get('interval_seconds', 'N/A')}s")
    except Exception as e:
        print(f"❌ BatchOptimizer check failed: {e}")
    
    # Step 4: FactoryScheduler 初期化とジョブ登録
    print_step(4, "FactoryScheduler ジョブ登録")
    try:
        scheduler = FactoryScheduler(factory_hub=factory_hub, base_dir=str(project_root))
        factory_hub.set_factory_scheduler(scheduler)
        
        # LoopHeal自動実行ジョブ（テスト用：短い間隔）
        scheduler.schedule_loop_heal_auto(
            interval_seconds=300,
            max_iterations=1,
            skip_tests=True
        )
        
        # ログローテーションジョブ
        scheduler.schedule_log_rotation(hour=3, minute=0)
        
        jobs = scheduler.get_scheduled_jobs()
        print(f"✅ Registered {len(jobs)} job(s)")
        for job in jobs:
            print(f"   - {job['id']}: {job['name']}")
            if job.get('next_run_time'):
                print(f"     Next run: {job['next_run_time']}")
    except Exception as e:
        print(f"❌ Scheduler setup failed: {e}")
    
    # Step 5: WatchDog 監視開始
    print_step(5, "WatchDog 監視開始")
    try:
        result = factory_hub.start_watchdog_monitoring()
        if check_result(result, "status", "started"):
            print(f"   Check interval: {result.get('check_interval_seconds', 'N/A')}s")
        
        # 少し待ってから状態確認
        time.sleep(5)
        status = factory_hub.get_watchdog_status()
        print(f"   Monitoring enabled: {status.get('monitoring_enabled')}")
        print(f"   Total checks: {status.get('total_checks', 0)}")
    except Exception as e:
        print(f"❌ WatchDog start failed: {e}")
    
    # Step 6: ログローテーション手動実行
    print_step(6, "ログローテーション手動実行")
    try:
        yesterday = datetime.now(timezone.utc) - timedelta(days=1)
        result = factory_hub.rotate_logs(target_date=yesterday)
        if check_result(result):
            print(f"   Compressed files: {len(result.get('compressed_files', []))}")
            print(f"   Moved files: {len(result.get('moved_files', []))}")
    except Exception as e:
        print(f"❌ Log rotation failed: {e}")
    
    # Step 7: Config Reload テスト
    print_step(7, "Config Reload テスト")
    try:
        # 現在の設定を取得
        config_status = factory_hub.get_config_status()
        print(f"   Config file: {config_status.get('config_file', 'N/A')}")
        
        # リロード実行
        result = factory_hub.reload_config()
        if check_result(result):
            changes = result.get('applied_changes', [])
            print(f"   Applied changes: {len(changes)}")
            for change in changes:
                print(f"     - {change}")
    except Exception as e:
        print(f"❌ Config reload failed: {e}")
    
    # Step 8: 全体状態確認
    print_step(8, "全体状態確認")
    try:
        # FactoryHub状態
        dashboard = factory_hub.get_dashboard_data()
        print(f"✅ FactoryHub dashboard accessible")
        
        # WatchDog状態
        watchdog_status = factory_hub.get_watchdog_status()
        print(f"✅ WatchDog monitoring: {watchdog_status.get('monitoring_enabled')}")
        
        # Scheduler状態
        if scheduler:
            jobs = scheduler.get_scheduled_jobs()
            print(f"✅ Scheduler jobs: {len(jobs)}")
        
        # Config状態
        config_status = factory_hub.get_config_status()
        print(f"✅ Config manager: {config_status.get('status')}")
        
    except Exception as e:
        print(f"❌ Status check failed: {e}")
    
    # 完了
    print("\n" + "="*60)
    print("Phase 1 運用確認完了")
    print("="*60)
    print("\n次のステップ:")
    print("  - サーバー再起動テスト（手動）")
    print("  - WatchDog異常検知テスト（手動）")
    print("  - 長時間稼働テスト（任意）")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())


