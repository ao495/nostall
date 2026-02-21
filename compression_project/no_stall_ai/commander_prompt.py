"""
commander_prompt.py
NoStall Commander - Interactive Prompt

対話型プロンプトから Commander のタスクを実行できます。
"""
import sys
import json
import os
from pathlib import Path

# WindowsのコンソールエンコーディングをUTF-8に設定
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        # Python 3.6以下ではreconfigureが使えない
        os.environ['PYTHONIOENCODING'] = 'utf-8'

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from no_stall_ai.no_stall.commander.dispatcher import dispatch_task
    from no_stall_ai.no_stall.commander.router import get_mini_class
except ImportError:
    print("エラー: commander.dispatcher または commander.router が見つかりません")
    sys.exit(1)


def execute_task(user_input: str) -> dict:
    """
    タスクを実行
    
    Parameters
    ----------
    user_input : str
        ユーザー入力テキスト
    
    Returns
    -------
    dict
        実行結果
    """
    # タスク意図を検出
    intent = dispatch_task(user_input)
    if not intent:
        return {
            "status": "error",
            "message": f"タスク意図が見つかりません: {user_input}",
            "suggestions": [
                "diagnose path",
                "plan path",
                "fix path",
                "fix path aggressive"
            ]
        }
    
    mini_name = intent.get("mini")
    task_name = intent.get("task")
    
    # Miniクラスを取得
    mini_class = get_mini_class(mini_name)
    if not mini_class:
        return {
            "status": "error",
            "message": f"Mini '{mini_name}' が利用できません"
        }
    
    # Miniインスタンスを作成
    mini_instance = mini_class()
    
    # Commander形式のhandle_taskを呼び出し
    kwargs = {k: v for k, v in intent.items() if k not in ("mini", "task")}
    result = mini_instance.handle_task_commander(task_name, **kwargs)
    
    return {
        "status": "ok",
        "intent": intent,
        "result": result
    }


def main():
    """メイン関数"""
    print("=" * 60)
    print("NoStall Commander - Interactive Prompt")
    print("=" * 60)
    print()
    print("利用可能なコマンド:")
    print("  - diagnose path    : PATH環境変数を診断")
    print("  - plan path        : PATH修復案をプレビュー")
    print("  - fix path         : PATHを安全に修復")
    print("  - fix path aggressive : PATHを攻め修復")
    print("  - quit / exit      : 終了")
    print()
    
    while True:
        try:
            user_input = input("nostall> ").strip()
            
            if not user_input:
                continue
            
            if user_input.lower() in ("quit", "exit", "q"):
                print("終了します。")
                break
            
            # タスクを実行
            result = execute_task(user_input)
            
            # 結果を表示
            if result.get("status") == "ok":
                print("\n[OK] タスク実行成功:")
                print(json.dumps(result, ensure_ascii=False, indent=2))
            else:
                print(f"\n[ERROR] エラー: {result.get('message', 'Unknown error')}")
                if "suggestions" in result:
                    print("\n推奨コマンド:")
                    for suggestion in result["suggestions"]:
                        print(f"  - {suggestion}")
            
            print()
        
        except KeyboardInterrupt:
            print("\n\n終了します。")
            break
        except Exception as e:
            print(f"\n[ERROR] エラーが発生しました: {e}")
            import traceback
            traceback.print_exc()
            print()


if __name__ == "__main__":
    main()

