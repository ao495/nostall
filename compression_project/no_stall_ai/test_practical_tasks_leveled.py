"""
test_practical_tasks_leveled.py
実務タスクの例（難易度3段階）

Level 1: 単発タスク系
Level 2: 条件分岐タスク
Level 3: 本番タスク
"""
import requests
import json
import time
from typing import Dict, Any

COMMANDER_URL = "http://127.0.0.1:8200"

def run_task(task_description: str, task_type: str, args: Dict[str, Any]) -> Dict[str, Any]:
    """
    タスクを実行
    
    Parameters
    ----------
    task_description : str
        タスクの説明
    task_type : str
        タスクタイプ
    args : Dict[str, Any]
        追加引数
    
    Returns
    -------
    Dict[str, Any]
        ループ結果
    """
    request = {
        "op": "clarify",
        "intent": task_type,
        "args": {
            "text": task_description,
            **args
        },
        "mode": "zero_token"
    }
    
    print(f"\nタスク: {task_description}")
    print(f"タイプ: {task_type}")
    print("Zero-Token Loop を実行中...")
    
    try:
        response = requests.post(
            f"{COMMANDER_URL}/zero_token/loop",
            json=request,
            params={"max_iterations": 10},
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        
        print(f"  ループID: {result.get('loop_id', 'N/A')}")
        print(f"  最終ステータス: {result.get('final_status', 'unknown')}")
        print(f"  実行時間: {result.get('duration_ms', 0):.1f}ms")
        print(f"  ステップ数: {result.get('iterations', 0)}")
        
        return result
    except Exception as e:
        print(f"エラー: {e}")
        return {}

def main():
    print("=" * 80)
    print("NoStall 実務タスク例（難易度3段階）")
    print("=" * 80)
    
    # Level 1: 単発タスク系
    print("\n" + "=" * 80)
    print("🟦 Level 1: 単発タスク系")
    print("=" * 80)
    
    print("\n[1-1] JSON ログから特定キーの抽出 + レポート生成")
    run_task(
        "JSON ログファイルから 'error' キーを抽出して、エラーログのレポートを生成する",
        "extract_log_keys",
        {"input_file": "logs.json", "keys": ["error", "level"], "output_format": "report"}
    )
    
    time.sleep(2)
    
    print("\n[1-2] 指定ディレクトリのファイル重複検出")
    run_task(
        "指定したディレクトリ内のファイルをスキャンして、重複ファイルを検出する",
        "detect_duplicate_files",
        {"directory": "./data", "algorithm": "md5"}
    )
    
    time.sleep(2)
    
    # Level 2: 条件分岐タスク
    print("\n" + "=" * 80)
    print("🟧 Level 2: 条件分岐タスク")
    print("=" * 80)
    
    print("\n[2-1] 環境変数チェック → 足りなければ補完 → 実行")
    run_task(
        "環境変数 'API_KEY' と 'API_URL' をチェックして、足りなければデフォルト値を設定してからスクリプトを実行する",
        "check_and_set_env",
        {"required_vars": ["API_KEY", "API_URL"], "default_values": {"API_KEY": "default_key", "API_URL": "http://localhost:8000"}}
    )
    
    time.sleep(2)
    
    print("\n[2-2] ポート衝突検出 → 自動 Kill → 再実行")
    run_task(
        "ポート 8080 が使用中かチェックして、使用中ならプロセスを kill してからアプリケーションを起動する",
        "port_conflict_resolution",
        {"port": 8080, "action": "kill_and_restart"}
    )
    
    time.sleep(2)
    
    # Level 3: 本番タスク
    print("\n" + "=" * 80)
    print("🟥 Level 3: 本番タスク")
    print("=" * 80)
    
    print("\n[3-1] ミニ生成タスク（Mini の scaffold を作る）")
    run_task(
        "新しい Mini の scaffold を作成する。FastAPI アプリケーション、ヘルスチェックエンドポイント、基本設定を含む",
        "create_mini",
        {"name": "example_mini", "port": 9001, "framework": "fastapi"}
    )
    
    time.sleep(2)
    
    print("\n[3-2] GitHub リポジトリ作成 → 自動 push → release draft")
    run_task(
        "GitHub リポジトリを作成して、コードを push し、リリースドラフトを作成する",
        "github_repo_setup",
        {"repo_name": "test_repo", "description": "Test repository", "create_release": True}
    )
    
    time.sleep(2)
    
    print("\n[3-3] ローカル LLM + API のハイブリッド呼び出しスクリプト生成")
    run_task(
        "ローカル LLM と外部 API を組み合わせて呼び出すスクリプトを生成する。フォールバック機能を含む",
        "create_hybrid_llm_script",
        {"local_llm": "llama", "api_fallback": True, "retry_logic": True}
    )
    
    time.sleep(2)
    
    print("\n[3-4] 自動復旧タスク（環境診断 → 修復 → OK までループ）")
    run_task(
        "環境を診断して、問題があれば修復し、OK になるまでループする自動復旧スクリプトを生成する",
        "auto_recovery_script",
        {"diagnostics": ["ports", "dependencies", "config"], "max_retries": 5}
    )
    
    print("\n" + "=" * 80)
    print("実務タスクの実行完了")
    print("=" * 80)
    print("\nダッシュボードで結果を確認してください:")
    print("  streamlit run loop_dashboard.py")
    print("\nパターン分析を実行してください:")
    print("  python analyze_patterns.py")

if __name__ == "__main__":
    main()




