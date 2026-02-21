#!/usr/bin/env python
"""
test_envfix_mini.py
EnvFix Miniのテストスクリプト
"""

import sys
from pathlib import Path

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from no_stall.mini_services.envfix_mini import EnvFixMini


def test_basic_diagnosis():
    """基本的な診断テスト"""
    print("=" * 60)
    print("🧪 EnvFix Mini - 基本診断テスト")
    print("=" * 60)
    print()
    
    mini = EnvFixMini()
    
    # PATH診断実行
    diagnosis = mini.diagnose_path()
    
    # サマリー表示
    summary = diagnosis["summary"]
    print("📊 診断サマリー:")
    print(f"  総パス数: {summary['total_paths']}")
    print(f"  有効なパス: {summary['valid_paths']}")
    print(f"  無効なパス: {summary['invalid_paths']}")
    print(f"  存在しないパス: {summary['missing_paths']}")
    print(f"  重複パス: {summary['duplicate_paths']}")
    print(f"  問題数: {summary['total_issues']}")
    print()
    
    # 推奨事項表示
    if diagnosis["recommendations"]:
        print("💡 推奨事項:")
        for i, rec in enumerate(diagnosis["recommendations"], 1):
            print(f"  {i}. {rec['message']}")
            if "paths" in rec:
                print(f"     対象パス数: {len(rec['paths'])}")
        print()
    
    # 存在しないパスの詳細（最初の5つ）
    if diagnosis["missing_paths"]:
        print("⚠️  存在しないパス（最初の5つ）:")
        for path in diagnosis["missing_paths"][:5]:
            print(f"     - {path}")
        if len(diagnosis["missing_paths"]) > 5:
            print(f"     ... 他 {len(diagnosis['missing_paths']) - 5} 個")
        print()
    
    # レポート保存
    report = mini.generate_report(diagnosis)
    saved_path = mini.save_report(report)
    print(f"✅ 診断レポートを保存しました:")
    print(f"   {saved_path}")
    print()
    
    return diagnosis


def test_task_handling():
    """タスク処理のテスト"""
    print("=" * 60)
    print("🧪 EnvFix Mini - タスク処理テスト")
    print("=" * 60)
    print()
    
    mini = EnvFixMini()
    
    # 診断タスク
    task_diagnose = {
        "type": "diagnose",
        "data": {}
    }
    
    result = mini.handle_task(task_diagnose)
    print("✅ 診断タスク実行結果:")
    print(f"  成功: {result['success']}")
    print(f"  サマリー: {result['summary']}")
    print()
    
    # チェックタスク
    task_check = {
        "type": "check",
        "data": {}
    }
    
    result = mini.handle_task(task_check)
    print("✅ チェックタスク実行結果:")
    print(f"  成功: {result['success']}")
    print(f"  問題あり: {result['has_issues']}")
    print()
    
    # 修復案生成タスク
    task_plan = {
        "type": "plan",
        "data": {
            "mode": "safe"
        }
    }
    
    result = mini.handle_task(task_plan)
    print("✅ 修復案生成タスク実行結果:")
    print(f"  成功: {result['success']}")
    print(f"  モード: {result['mode']}")
    print(f"  元のパス数: {result['plan']['original_count']}")
    print(f"  修復後のパス数: {result['plan']['cleaned_count']}")
    print(f"  削除されるパス数: {result['plan']['changes']['removed_count']}")
    print()
    
    # 修復タスク（ドライラン）
    task_fix = {
        "type": "fix",
        "data": {
            "mode": "safe",
            "dry_run": True  # 実際には適用しない
        }
    }
    
    result = mini.handle_task(task_fix)
    print("✅ 修復タスク実行結果（ドライラン）:")
    print(f"  成功: {result['success']}")
    print(f"  ドライラン: {result['dry_run']}")
    print(f"  適用結果: {result['apply_result']['message']}")
    print()


if __name__ == "__main__":
    print()
    
    # 基本診断テスト
    diagnosis = test_basic_diagnosis()
    
    # タスク処理テスト
    test_task_handling()
    
    print("=" * 60)
    print("✅ すべてのテストが完了しました")
    print("=" * 60)

