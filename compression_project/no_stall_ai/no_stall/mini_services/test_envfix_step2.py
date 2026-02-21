#!/usr/bin/env python
"""
test_envfix_step2.py
EnvFix Mini STEP2（PATH修復エンジン）のテストスクリプト
"""

import sys
from pathlib import Path

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from no_stall.mini_services.envfix_mini import EnvFixMini


def test_backup():
    """バックアップ機能のテスト"""
    print("=" * 60)
    print("🧪 STEP2: バックアップ機能テスト")
    print("=" * 60)
    print()
    
    mini = EnvFixMini()
    
    backup_path = mini.backup_path()
    print(f"✅ バックアップを作成しました:")
    print(f"   {backup_path}")
    print()
    
    return backup_path


def test_patch_plan():
    """修復案生成のテスト"""
    print("=" * 60)
    print("🧪 STEP2: 修復案生成テスト")
    print("=" * 60)
    print()
    
    mini = EnvFixMini()
    
    # 安全モード
    print("📋 安全モードの修復案:")
    plan_safe = mini.generate_patch_plan(mode="safe")
    print(f"  元のパス数: {plan_safe['original_count']}")
    print(f"  修復後のパス数: {plan_safe['cleaned_count']}")
    print(f"  削除される無効パス: {len(plan_safe['removed_invalid'])}")
    print(f"  削除される重複パス: {len(plan_safe['removed_duplicates'])}")
    print()
    
    # 攻めモード
    print("📋 攻めモードの修復案:")
    plan_aggressive = mini.generate_patch_plan(mode="aggressive")
    print(f"  元のパス数: {plan_aggressive['original_count']}")
    print(f"  修復後のパス数: {plan_aggressive['cleaned_count']}")
    print(f"  削除される無効パス: {len(plan_aggressive['removed_invalid'])}")
    print(f"  削除される重複パス: {len(plan_aggressive['removed_duplicates'])}")
    print(f"  削除されるファイルパス: {len(plan_aggressive['removed_file_paths'])}")
    print()
    
    return plan_safe, plan_aggressive


def test_apply_patch_dry_run():
    """修復適用のテスト（ドライラン）"""
    print("=" * 60)
    print("🧪 STEP2: 修復適用テスト（ドライラン）")
    print("=" * 60)
    print()
    
    mini = EnvFixMini()
    
    # 修復案を生成
    plan = mini.generate_patch_plan(mode="safe")
    
    # ドライランで適用
    result = mini.apply_patch(plan=plan, dry_run=True)
    
    print("✅ ドライラン結果:")
    print(f"  成功: {result['success']}")
    print(f"  ドライラン: {result['dry_run']}")
    print(f"  メッセージ: {result['message']}")
    print()
    
    if result.get("backup_path"):
        print(f"  バックアップ: {result['backup_path']}")
        print()
    
    return result


def test_integration():
    """統合テスト（バックアップ → 診断 → 修復案 → 適用）"""
    print("=" * 60)
    print("🧪 STEP2: 統合テスト")
    print("=" * 60)
    print()
    
    mini = EnvFixMini()
    
    # 1. バックアップ
    print("1️⃣ バックアップ作成...")
    backup_path = mini.backup_path()
    print(f"   ✅ {backup_path}")
    print()
    
    # 2. 診断
    print("2️⃣ PATH診断...")
    diagnosis = mini.diagnose_path()
    print(f"   総パス数: {diagnosis['summary']['total_paths']}")
    print(f"   問題数: {diagnosis['summary']['total_issues']}")
    print()
    
    # 3. 修復案生成
    print("3️⃣ 修復案生成...")
    plan = mini.generate_patch_plan(mode="safe")
    print(f"   元のパス数: {plan['original_count']}")
    print(f"   修復後のパス数: {plan['cleaned_count']}")
    print(f"   削除されるパス数: {plan['changes']['removed_count']}")
    print()
    
    # 4. ドライラン適用
    print("4️⃣ 修復適用（ドライラン）...")
    result = mini.apply_patch(plan=plan, dry_run=True)
    print(f"   ✅ {result['message']}")
    print()
    
    print("=" * 60)
    print("✅ 統合テスト完了")
    print("=" * 60)
    print()
    print("💡 実際に適用する場合は:")
    print("   result = mini.apply_patch(plan=plan, dry_run=False)")
    print()


if __name__ == "__main__":
    print()
    
    # バックアップテスト
    test_backup()
    
    # 修復案生成テスト
    test_patch_plan()
    
    # ドライラン適用テスト
    test_apply_patch_dry_run()
    
    # 統合テスト
    test_integration()
    
    print("=" * 60)
    print("✅ すべてのテストが完了しました")
    print("=" * 60)
    print()
    print("⚠️  注意: 実際のPATH適用は dry_run=False で実行してください")
    print("   適用前に必ずバックアップが作成されます")

