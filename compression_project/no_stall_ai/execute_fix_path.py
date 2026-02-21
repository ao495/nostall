"""
execute_fix_path.py
PATH修復実行スクリプト（Safe Mode）

自動バックアップ付きでPATHを安全に修復します。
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


def execute_fix_path():
    """PATH修復を実行"""
    print("="*60)
    print("PATH修復実行（Safe Mode）")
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
    
    # Step 2: バックアップ作成
    print("\n[Step 2] バックアップ作成中...")
    try:
        backup_path = mini_instance.backup_path()
        print(f"[OK] バックアップ作成成功: {backup_path}")
    except Exception as e:
        print(f"[ERROR] バックアップ作成失敗: {e}")
        return False
    
    # Step 3: 実修復実行
    print("\n[Step 3] PATH修復を実行中...")
    print("[注意] この操作は管理者権限が必要な場合があります。")
    print("       エラーが発生した場合は、管理者として実行してください。\n")
    
    try:
        apply_result = mini_instance.apply_patch(plan=plan, dry_run=False, create_backup=True)
        
        if apply_result.get("success"):
            print("\n" + "="*60)
            print("[SUCCESS] PATH修復が完了しました！")
            print("="*60)
            print(f"  バックアップ: {apply_result.get('backup_path')}")
            print(f"  新しいPATH長: {len(plan['new_path'])} 文字")
            print(f"  削除されたパス数: {plan['changes']['removed_count']} 個")
            print(f"  保持されたパス数: {plan['changes']['kept_count']} 個")
            print("\n[重要] 新しいPATHは新しいシェルで有効になります。")
            print("       現在のシェルを再起動するか、新しいシェルを開いてください。")
            print("\n[復元方法] バックアップファイルからPATHを復元できます:")
            print(f"       バックアップファイル: {backup_path}")
            return True
        else:
            error_msg = apply_result.get('error', 'Unknown error')
            print(f"\n[ERROR] PATH修復失敗: {error_msg}")
            
            # 管理者権限が必要な場合のヒント
            if "Access" in error_msg or "権限" in error_msg or "permission" in error_msg.lower():
                print("\n[ヒント] 管理者権限が必要な可能性があります。")
                print("        管理者としてPowerShellを開いて再実行してください。")
            
            return False
    
    except Exception as e:
        print(f"\n[ERROR] 修復実行中にエラーが発生しました: {e}")
        import traceback
        traceback.print_exc()
        
        # 管理者権限が必要な場合のヒント
        if "Access" in str(e) or "権限" in str(e) or "permission" in str(e).lower():
            print("\n[ヒント] 管理者権限が必要な可能性があります。")
            print("        管理者としてPowerShellを開いて再実行してください。")
        
        return False


if __name__ == "__main__":
    success = execute_fix_path()
    if success:
        print("\n" + "="*60)
        print("[SUCCESS] PATH修復が正常に完了しました！")
        print("="*60)
        print("\n次のステップ: STEP4（ツール検出 Mini）に進む準備ができました。")
    else:
        print("\n" + "="*60)
        print("[INFO] PATH修復が完了しませんでした")
        print("="*60)
        print("\n管理者権限が必要な場合は、管理者として実行してください。")











