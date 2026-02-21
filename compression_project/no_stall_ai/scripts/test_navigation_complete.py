"""
test_navigation_complete.py
Navigation監視の完全テスト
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
from no_stall.hooks.navigation_watch import start_watching, stop_watching, get_current_context


def main():
    """メイン関数"""
    print("="*60)
    print("Navigation監視 完全テスト")
    print("="*60)
    
    # LoggerMiniを初期化
    base_dir = Path(__file__).resolve().parents[1]
    logger = LoggerMini(LoggerConfig(base_dir=base_dir))
    
    # Navigation監視を開始
    print("\n[1] Navigation監視を開始...")
    start_watching(logger)
    print("[OK] Navigation監視が開始されました")
    
    # 現在のコンテキストを取得
    print("\n[2] 現在のコンテキストを取得...")
    context = get_current_context()
    print(f"  cwd: {context.get('cwd')}")
    print(f"  project: {context.get('project')}")
    
    # テスト1: ディレクトリを変更
    print("\n[テスト1] 作業ディレクトリを変更します...")
    original_cwd = Path(os.getcwd())  # Pathオブジェクトに変換
    test_dirs = [
        base_dir / "no_stall",
        base_dir / "scripts",
        original_cwd
    ]
    
    for test_dir in test_dirs:
        if test_dir.exists():
            os.chdir(test_dir)
            time.sleep(1.5)  # 監視スレッドが検出するまで待つ
            context = get_current_context()
            print(f"  移動先: {test_dir.name}")
            print(f"    コンテキスト: cwd={context.get('cwd')}, project={context.get('project')}")
    
    # 少し待ってから監視を停止
    time.sleep(2)
    stop_watching()
    
    # 今日のサマリーを表示
    print("\n[3] 今日のログサマリー:")
    summary = logger.get_summary_today()
    print(f"  navigation: {summary['summary']['navigation']}")
    
    # ログファイルを確認
    nav_log_file = base_dir / "data" / "logs" / "navigation" / f"{summary['date']}.jsonl"
    if nav_log_file.exists():
        print(f"\n[4] Navigationログファイルを確認:")
        with nav_log_file.open("r", encoding="utf-8") as f:
            lines = f.readlines()
            print(f"  ログ行数: {len(lines)}")
            if lines:
                import json
                last_log = json.loads(lines[-1])
                print(f"  最後のログ: {last_log.get('payload', {}).get('path', 'N/A')}")
    
    print("\n" + "="*60)
    print("テスト完了")
    print("="*60)


if __name__ == "__main__":
    main()









