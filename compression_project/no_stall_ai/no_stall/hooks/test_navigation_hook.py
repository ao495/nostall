"""
Navigation Hook テストスクリプト
================================
PowerShell Navigation Hook と Python Navigation Watcher の動作確認
"""

import os
import sys
import time
import requests
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.mini_services.logger_mini import LoggerMini, LoggerConfig
from no_stall.hooks.navigation_watch import (
    NavigationWatcher,
    start_watching,
    stop_watching,
    get_current_context
)


def test_logger_mini():
    """LoggerMiniの基本動作確認"""
    print("\n=== Test 1: LoggerMini Basic ===")
    base_dir = BASE
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))
    
    # テストログを記録
    test_path = str(Path.home())
    logger.log_navigation(
        path=test_path,
        reason="test",
        source="test_script"
    )
    
    print(f"✓ Navigation log recorded: {test_path}")
    
    # サマリーを取得
    summary = logger.get_summary_today()
    print(f"✓ Today's summary: {summary}")
    
    return logger


def test_navigation_watcher():
    """NavigationWatcherの動作確認"""
    print("\n=== Test 2: NavigationWatcher ===")
    base_dir = BASE
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))
    watcher = NavigationWatcher(logger_mini=logger, check_interval=0.5)
    
    # 監視を開始
    watcher.start()
    print("✓ NavigationWatcher started")
    
    # 少し待機
    time.sleep(1)
    
    # 現在のコンテキストを取得
    context = watcher.get_current_context()
    print(f"✓ Current context: {context}")
    
    # 監視を停止
    watcher.stop()
    print("✓ NavigationWatcher stopped")
    
    return watcher


def test_global_functions():
    """グローバル関数の動作確認"""
    print("\n=== Test 3: Global Functions ===")
    base_dir = BASE
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))
    
    # 監視を開始
    start_watching(logger)
    print("✓ start_watching() called")
    
    time.sleep(1)
    
    # コンテキストを取得
    context = get_current_context()
    print(f"✓ get_current_context(): {context}")
    
    # 監視を停止
    stop_watching()
    print("✓ stop_watching() called")


def test_commander_api():
    """Commander APIの動作確認"""
    print("\n=== Test 4: Commander API ===")
    commander_url = "http://127.0.0.1:8200"
    
    try:
        # ヘルスチェック
        response = requests.get(f"{commander_url}/health", timeout=2)
        if response.status_code == 200:
            print(f"✓ Commander is running: {response.json()}")
        else:
            print(f"✗ Commander returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("✗ Commander is not running (connection refused)")
        print("  Start Commander first: python -m no_stall.commander")
        return False
    except Exception as e:
        print(f"✗ Error connecting to Commander: {e}")
        return False
    
    # Navigationログを送信
    test_path = str(Path.cwd())
    try:
        response = requests.post(
            f"{commander_url}/logger/navigation",
            json={
                "path": test_path,
                "reason": "test",
                "source": "test_script"
            },
            timeout=2
        )
        if response.status_code == 200:
            print(f"✓ Navigation log sent to Commander: {test_path}")
        else:
            print(f"✗ Failed to send log: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Error sending log: {e}")
        return False
    
    return True


def test_powershell_hook_instructions():
    """PowerShell Hookのインストール手順を表示"""
    print("\n=== Test 5: PowerShell Hook Installation ===")
    hook_script = BASE / "no_stall" / "hooks" / "install_navigation_hook.ps1"
    
    if hook_script.exists():
        print(f"✓ Hook installation script found: {hook_script}")
        print("\nTo install PowerShell hook, run:")
        print(f"  pwsh -ExecutionPolicy Bypass -File \"{hook_script}\"")
        print("\nOr with custom Commander URL:")
        print(f"  pwsh -ExecutionPolicy Bypass -File \"{hook_script}\" -CommanderUrl http://127.0.0.1:8200")
    else:
        print(f"✗ Hook installation script not found: {hook_script}")


def main():
    """メインテスト実行"""
    print("=" * 60)
    print("NoStall Navigation Hook Test Suite")
    print("=" * 60)
    
    try:
        # Test 1: LoggerMini
        logger = test_logger_mini()
        
        # Test 2: NavigationWatcher
        watcher = test_navigation_watcher()
        
        # Test 3: Global Functions
        test_global_functions()
        
        # Test 4: Commander API
        commander_available = test_commander_api()
        
        # Test 5: PowerShell Hook Instructions
        test_powershell_hook_instructions()
        
        print("\n" + "=" * 60)
        print("Test Summary")
        print("=" * 60)
        print("✓ LoggerMini: OK")
        print("✓ NavigationWatcher: OK")
        print("✓ Global Functions: OK")
        if commander_available:
            print("✓ Commander API: OK")
        else:
            print("⚠ Commander API: Not available (start Commander to test)")
        print("✓ PowerShell Hook: Instructions provided")
        print("\nAll tests completed!")
        
    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()











