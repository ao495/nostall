"""
reset_rules_manager_init.py
RulesManagerMiniの初期値ファイルをリセットするスクリプト

使い方:
    python -m no_stall.scripts.reset_rules_manager_init
"""

import sys
from pathlib import Path

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from no_stall_ai.no_stall.minis.rules_manager_mini import RulesManagerMini


def reset_rules_manager_files():
    """RulesManagerMiniの初期値ファイルをリセット"""
    print("=" * 60)
    print("RulesManagerMini 初期値ファイルのリセット")
    print("=" * 60)
    
    # RulesManagerMiniの設定に合わせてconfigディレクトリを取得
    config_dir = Path("config")
    elo_file = config_dir / "mini_elo_ratings.json"
    synergy_file = config_dir / "mini_synergy_map.json"
    
    # ファイルを削除
    deleted_files = []
    
    if elo_file.exists():
        elo_file.unlink()
        deleted_files.append(str(elo_file))
        print(f"✅ 削除: {elo_file}")
    else:
        print(f"ℹ️  ファイルが存在しません: {elo_file}")
    
    if synergy_file.exists():
        synergy_file.unlink()
        deleted_files.append(str(synergy_file))
        print(f"✅ 削除: {synergy_file}")
    else:
        print(f"ℹ️  ファイルが存在しません: {synergy_file}")
    
    if deleted_files:
        print(f"\n✅ {len(deleted_files)}個のファイルを削除しました")
        print("\n次のステップ:")
        print("  1. RulesManagerMiniを起動して初期値を生成:")
        print("     python -m no_stall.scripts.start_upper_layer_minis --mini rules")
        print("\n  2. 全Miniを起動:")
        print("     python -m no_stall.scripts.start_upper_layer_minis --background")
        print("\n  3. 統合テストを実行:")
        print("     python -m no_stall.tests.test_upper_layer_minis_integration")
    else:
        print("\nℹ️  削除するファイルがありませんでした")
        print("   RulesManagerMiniを起動すると、新しい初期値ファイルが生成されます")
    
    print("=" * 60)


if __name__ == "__main__":
    reset_rules_manager_files()







