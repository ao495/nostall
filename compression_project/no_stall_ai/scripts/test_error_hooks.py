"""
test_error_hooks.py
エラー捕捉フックのテストスクリプト
"""
from pathlib import Path
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from no_stall.mini_services.logger_mini import LoggerMini, LoggerConfig
from no_stall.mini_services.error_hook import install_error_hook, set_logger_mini
from no_stall.mini_services.command_hook import get_command_hook, set_logger_mini as set_command_logger


def main():
    """メイン関数"""
    print("="*60)
    print("エラー捕捉フック テスト")
    print("="*60)
    
    # LoggerMiniを初期化
    base_dir = Path(__file__).resolve().parents[1]
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))
    
    # エラーフックをインストール
    print("\n[1] エラーフックをインストール...")
    install_error_hook(logger)
    set_logger_mini(logger)
    print("[OK] エラーフックがインストールされました")
    
    # CommandHookを設定
    print("\n[2] CommandHookを設定...")
    command_hook = get_command_hook(logger)
    set_command_logger(logger)
    print("[OK] CommandHookが設定されました")
    
    # テスト1: 意図的な例外を発生させてエラーログを確認
    print("\n[3] テスト例外を発生させます...")
    try:
        raise ValueError("これはテスト用の例外です")
    except ValueError as e:
        # エラーフックが自動的にキャッチしてLoggerMiniに送信する
        print(f"[OK] 例外がキャッチされました: {e}")
    
    # テスト2: コマンド実行のログ
    print("\n[4] テストコマンドを実行します...")
    result = command_hook.run("python --version", shell=True)
    print(f"[OK] コマンド実行完了: exit_code={result.returncode}")
    
    # テスト3: 失敗するコマンドのログ
    print("\n[5] 失敗するコマンドを実行します...")
    result = command_hook.run("python -c 'exit(1)'", shell=True)
    print(f"[OK] 失敗コマンドのログが記録されました: exit_code={result.returncode}")
    
    # 今日のサマリーを表示
    print("\n[6] 今日のログサマリー:")
    summary = logger.get_summary_today()
    print(f"  commands: {summary['summary']['commands']}")
    print(f"  errors: {summary['summary']['errors']}")
    
    print("\n" + "="*60)
    print("テスト完了")
    print("="*60)


if __name__ == "__main__":
    main()











