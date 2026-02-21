"""
test_fix_path_safe.py
PATH修復の安全テスト（dry-run + 実修復）

まずdry-runで確認してから、実修復を実行します。
"""
import sys
import json
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# WindowsのコンソールエンコーディングをUTF-8に設定
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        import os
        os.environ['PYTHONIOENCODING'] = 'utf-8'

try:
    from no_stall_ai.no_stall.commander.dispatcher import dispatch_task
    from no_stall_ai.no_stall.commander.router import get_mini_class
except ImportError as e:
    print(f"[ERROR] インポートエラー: {e}")
    sys.exit(1)


def test_fix_path_safe():
    """PATH修復を安全にテスト"""
    print("="*60)
    print("PATH修復テスト（Safe Mode）")
    print("="*60)
    
    # Miniクラスを取得
    mini_class = get_mini_class("envfix")
    if not mini_class:
        print("[ERROR] EnvFixMini が利用できません")
        return False
    
    mini_instance = mini_class()
    
    # Step 1: 修復案を生成（プレビュー）
    print("\n[Step 1] 修復案を生成中...")
    plan = mini_instance.generate_patch_plan(mode="safe")
    
    print(f"\n[INFO] 修復案:")
    print(f"  元のパス数: {plan['original_count']}")
    print(f"  修復後のパス数: {plan['cleaned_count']}")
    print(f"  削除されるパス数: {plan['changes']['removed_count']}")
    print(f"\n  削除される存在しないパス:")
    for path in plan['removed_invalid']:
        print(f"    - {path}")
    print(f"\n  削除される重複パス（最初の5個）:")
    for path in plan['removed_duplicates'][:5]:
        print(f"    - {path}")
    if len(plan['removed_duplicates']) > 5:
        print(f"    ... 他 {len(plan['removed_duplicates']) - 5} 個")
    
    # Step 2: バックアップ作成テスト
    print("\n[Step 2] バックアップ作成テスト...")
    try:
        backup_path = mini_instance.backup_path()
        print(f"[OK] バックアップ作成成功: {backup_path}")
    except Exception as e:
        print(f"[ERROR] バックアップ作成失敗: {e}")
        return False
    
    # Step 3: ユーザー確認
    print("\n" + "="*60)
    print("修復を実行しますか？")
    print("="*60)
    print("この操作は:")
    print("  - 自動バックアップを作成します")
    print("  - 存在しないパスと重複パスを削除します")
    print("  - 新しいシェルで有効になります")
    print("\n続行する場合は 'yes' を入力してください:")
    
    try:
        user_input = input("> ").strip().lower()
        if user_input != "yes":
            print("[INFO] 修復をキャンセルしました")
            return False
    except KeyboardInterrupt:
        print("\n[INFO] 修復をキャンセルしました")
        return False
    
    # Step 4: 実修復実行
    print("\n[Step 3] PATH修復を実行中...")
    try:
        apply_result = mini_instance.apply_patch(plan=plan, dry_run=False, create_backup=True)
        
        if apply_result.get("success"):
            print("\n[SUCCESS] PATH修復が完了しました！")
            print(f"  バックアップ: {apply_result.get('backup_path')}")
            print(f"  新しいPATH長: {len(plan['new_path'])} 文字")
            print(f"  削除されたパス数: {plan['changes']['removed_count']} 個")
            print("\n[注意] 新しいPATHは新しいシェルで有効になります。")
            print("       現在のシェルを再起動するか、新しいシェルを開いてください。")
            return True
        else:
            print(f"\n[ERROR] PATH修復失敗: {apply_result.get('error')}")
            return False
    
    except Exception as e:
        print(f"\n[ERROR] 修復実行中にエラーが発生しました: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_fix_path_safe()
    if success:
        print("\n" + "="*60)
        print("[SUCCESS] すべてのテストが成功しました！")
        print("="*60)
    else:
        print("\n" + "="*60)
        print("[INFO] テストが完了しました（修復は実行されませんでした）")
        print("="*60)











