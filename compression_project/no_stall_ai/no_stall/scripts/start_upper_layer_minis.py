"""
start_upper_layer_minis.py
上位3Miniを起動するスクリプト

使い方:
    python -m no_stall.scripts.start_upper_layer_minis

または個別起動:
    python -m no_stall.scripts.start_upper_layer_minis --mini messenger
    python -m no_stall.scripts.start_upper_layer_minis --mini metaprompt
    python -m no_stall.scripts.start_upper_layer_minis --mini rules
"""

import sys
import argparse
import subprocess
import time
from pathlib import Path
import os

# Windows環境でのUTF-8エンコーディング設定
if sys.platform == "win32":
    os.environ["PYTHONIOENCODING"] = "utf-8"
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# 正しいインポートパスを使用
from no_stall_ai.no_stall.minis import MessengerMini, MetapromptMini, RulesManagerMini


def start_messenger_mini(hub_api_url: str = None, task_port: int = None):
    """MessengerMiniを起動"""
    print(f"📨 MessengerMiniを起動中... (task_port={task_port or 'auto'})")
    messenger = MessengerMini(
        mini_id="messenger_mini_001",
        hub_api_url=hub_api_url,
        task_port=task_port or 9000  # デフォルト: 9000
    )
    messenger.run()


def start_metaprompt_mini(hub_api_url: str = None, task_port: int = None):
    """MetaPromptMiniを起動"""
    print(f"🎯 MetaPromptMiniを起動中... (task_port={task_port or 'auto'})")
    metaprompt = MetapromptMini(
        mini_id="metaprompt_mini_001",
        hub_api_url=hub_api_url,
        task_port=task_port or 9001  # デフォルト: 9001
    )
    metaprompt.run()


def start_rules_manager_mini(hub_api_url: str = None, task_port: int = None):
    """RulesManagerMiniを起動"""
    print(f"📋 RulesManagerMiniを起動中... (task_port={task_port or 'auto'})")
    rules_manager = RulesManagerMini(
        mini_id="rules_manager_mini_001",
        hub_api_url=hub_api_url,
        task_port=task_port or 9002  # デフォルト: 9002
    )
    rules_manager.run()


def start_all_minis(hub_api_url: str = None, background: bool = False):
    """全Miniを起動"""
    # Mini名からargparse引数へのマッピング
    mini_name_to_arg = {
        "MessengerMini": "messenger",
        "MetaPromptMini": "metaprompt",
        "RulesManagerMini": "rules",
    }
    
    minis = [
        ("MessengerMini", start_messenger_mini),
        ("MetaPromptMini", start_metaprompt_mini),
        ("RulesManagerMini", start_rules_manager_mini),
    ]
    
    if background:
        # バックグラウンドで起動
        processes = []
        for name, start_func in minis:
            print(f"\n🚀 {name}をバックグラウンドで起動...")
            # マッピング辞書から正しい引数を取得
            mini_arg = mini_name_to_arg.get(name, name.lower().replace("mini", ""))
            
            if sys.platform == "win32":
                # Windowsの場合
                process = subprocess.Popen(
                    [sys.executable, __file__, "--mini", mini_arg],
                    creationflags=subprocess.CREATE_NEW_CONSOLE
                )
            else:
                # Unix系の場合
                process = subprocess.Popen(
                    [sys.executable, __file__, "--mini", mini_arg],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
            processes.append((name, process))
            time.sleep(1)  # 起動間隔
        
        print("\n✅ 全Miniをバックグラウンドで起動しました")
        print("   停止するには各プロセスを終了してください")
        
        return processes
    else:
        # フォアグラウンドで起動（最初の1つだけ）
        print("⚠️  フォアグラウンドモードでは1つのMiniのみ起動します")
        print("   バックグラウンドで起動するには --background オプションを使用してください")
        start_messenger_mini(hub_api_url)


def main():
    parser = argparse.ArgumentParser(description="上位3Miniを起動")
    parser.add_argument(
        "--mini",
        choices=["messenger", "metaprompt", "rules"],
        help="起動するMiniを指定（省略時は全Mini）"
    )
    parser.add_argument(
        "--hub-url",
        default="http://127.0.0.1:8100",
        help="Hub API URL"
    )
    parser.add_argument(
        "--port",
        type=int,
        help="タスクAPI用のポート番号（省略時はデフォルト値を使用）"
    )
    parser.add_argument(
        "--background",
        action="store_true",
        help="バックグラウンドで起動"
    )
    
    args = parser.parse_args()
    
    if args.mini == "messenger":
        start_messenger_mini(args.hub_url, args.port)
    elif args.mini == "metaprompt":
        start_metaprompt_mini(args.hub_url, args.port)
    elif args.mini == "rules":
        start_rules_manager_mini(args.hub_url, args.port)
    else:
        start_all_minis(args.hub_url, args.background)


if __name__ == "__main__":
    main()

