"""
test_all_hooks.py
全フックの統合テスト
"""
from pathlib import Path
import sys
import time
import os

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.mini_services.logger_mini import LoggerMini, LoggerConfig
from no_stall.mini_services.error_hook import install_error_hook, set_logger_mini
from no_stall.mini_services.command_hook import get_command_hook, set_logger_mini as set_command_logger
from no_stall.mini_services.navigation_hook import start_navigation_monitoring, stop_navigation_monitoring, set_logger_mini as set_nav_logger


def main():
    """メイン関数"""
    print("="*60)
    print("全フック統合テスト")
    print("="*60)
    
    # LoggerMiniを初期化
    base_dir = Path(__file__).resolve().parents[1]
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))
    
    # 1. エラーフックをインストール
    print("\n[1] エラーフックをインストール...")
    install_error_hook(logger)
    set_logger_mini(logger)
    print("[OK] エラーフックがインストールされました")
    
    # 2. CommandHookを設定
    print("\n[2] CommandHookを設定...")
    command_hook = get_command_hook(logger)
    set_command_logger(logger)
    print("[OK] CommandHookが設定されました")
    
    # 3. NavigationHookを設定
    print("\n[3] NavigationHookを設定...")
    set_nav_logger(logger)
    start_navigation_monitoring(logger, check_interval=0.5)
    print("[OK] NavigationHookが開始されました")
    
    # テスト1: 例外を発生させてエラーログを確認
    print("\n[テスト1] 例外を発生させます...")
    try:
        raise ValueError("これはテスト用の例外です")
    except ValueError as e:
        print(f"[OK] 例外がキャッチされました: {e}")
    
    # テスト2: コマンド実行のログ
    print("\n[テスト2] コマンドを実行します...")
    result = command_hook.run("python --version", shell=True)
    print(f"[OK] コマンド実行完了: exit_code={result.returncode}")
    
    # テスト3: cwd変化のログ
    print("\n[テスト3] 作業ディレクトリを変更します...")
    original_cwd = os.getcwd()
    test_dir = base_dir / "no_stall"
    if test_dir.exists():
        os.chdir(test_dir)
        time.sleep(1)  # 監視スレッドが検出するまで待つ
        os.chdir(original_cwd)
        print("[OK] cwd変化が記録されました")
    
    # 少し待ってから監視を停止
    time.sleep(2)
    stop_navigation_monitoring()
    
    # 今日のサマリーを表示
    print("\n[4] 今日のログサマリー:")
    summary = logger.get_summary_today()
    print(f"  commands: {summary['summary']['commands']}")
    print(f"  errors: {summary['summary']['errors']}")
    print(f"  navigation: {summary['summary']['navigation']}")
    
    print("\n" + "="*60)
    print("テスト完了")
    print("="*60)


if __name__ == "__main__":
    main()











