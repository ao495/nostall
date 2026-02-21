"""
test_practical_task.py
実務タスクの例: create_helper_script

Zero-Token Loop に実務タスクを任せる例
"""
import requests
import json
import time

COMMANDER_URL = "http://127.0.0.1:8200"

def create_helper_script(task_description: str, language: str = "python", style: str = "cli"):
    """
    ヘルパースクリプトを作成するタスクを Zero-Token Loop に任せる
    
    Parameters
    ----------
    task_description : str
        タスクの説明
    language : str
        言語（python, bash, etc.）
    style : str
        スタイル（cli, library, etc.）
    
    Returns
    -------
    Dict[str, Any]
        ループ結果
    """
    request = {
        "op": "clarify",
        "intent": "create_helper_script",
        "args": {
            "text": task_description,
            "language": language,
            "style": style,
        },
        "mode": "zero_token"
    }
    
    print(f"タスク: {task_description}")
    print(f"言語: {language}, スタイル: {style}")
    print("\nZero-Token Loop を実行中...")
    
    try:
        response = requests.post(
            f"{COMMANDER_URL}/zero_token/loop",
            json=request,
            params={"max_iterations": 10},
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        
        print(f"\nループID: {result.get('loop_id', 'N/A')}")
        print(f"最終ステータス: {result.get('final_status', 'unknown')}")
        print(f"実行時間: {result.get('duration_ms', 0):.1f}ms")
        print(f"ステップ数: {result.get('iterations', 0)}")
        
        # パターン使用状況を表示
        history = result.get("history", [])
        pattern_used = False
        for step in history:
            if isinstance(step, dict):
                steps = step.get("steps", [])
                for s in steps:
                    if s.get("pattern_applied"):
                        pattern_used = True
                        print(f"Good Pattern 使用: {s.get('pattern_hash', 'unknown')}")
                        break
        
        if not pattern_used:
            print("Good Pattern は使用されませんでした（学習前またはパターンが見つかりませんでした）")
        
        return result
    except Exception as e:
        print(f"エラー: {e}")
        return {}

def main():
    print("=" * 80)
    print("NoStall 実務タスク例: create_helper_script")
    print("=" * 80)
    
    # 例1: ポートスキャンツール
    print("\n" + "-" * 80)
    print("例1: ポートスキャンツール")
    print("-" * 80)
    result1 = create_helper_script(
        "ポートスキャンツールを作りたい。指定したポート範囲をスキャンして、開いているポートをリストアップする",
        language="python",
        style="cli"
    )
    
    time.sleep(2)
    
    # 例2: ログ解析ツール
    print("\n" + "-" * 80)
    print("例2: ログ解析ツール")
    print("-" * 80)
    result2 = create_helper_script(
        "ログ解析ツールを作りたい。ログファイルを読み込んで、エラーログを抽出して統計を表示する",
        language="python",
        style="cli"
    )
    
    time.sleep(2)
    
    # 例3: ファイル整理スクリプト
    print("\n" + "-" * 80)
    print("例3: ファイル整理スクリプト")
    print("-" * 80)
    result3 = create_helper_script(
        "ファイル整理スクリプトを作りたい。指定したディレクトリ内のファイルを拡張子ごとに分類して整理する",
        language="python",
        style="cli"
    )
    
    print("\n" + "=" * 80)
    print("実務タスクの実行完了")
    print("=" * 80)
    print("\nダッシュボードで結果を確認してください:")
    print("  streamlit run loop_dashboard.py")

if __name__ == "__main__":
    main()




