"""
check_rules_files.py
RulesManagerMiniのファイル保存場所を確認するスクリプト

使い方:
    python -m no_stall.scripts.check_rules_files
"""

import sys
from pathlib import Path

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

from no_stall_ai.no_stall.minis.rules_manager_mini import RulesManagerMini


def check_rules_files():
    """RulesManagerMiniのファイル保存場所を確認"""
    print("=" * 60)
    print("RulesManagerMini ファイル保存場所の確認")
    print("=" * 60)
    
    # RulesManagerMiniのインスタンスを作成（実際には起動しない）
    rules_manager = RulesManagerMini()
    
    elo_file = rules_manager.rules_dir / "mini_elo_ratings.json"
    synergy_file = rules_manager.rules_dir / "mini_synergy_map.json"
    
    print(f"\n📁 Configディレクトリ:")
    print(f"   {rules_manager.rules_dir.resolve()}")
    
    print(f"\n📄 ELOファイル:")
    print(f"   {elo_file.resolve()}")
    if elo_file.exists():
        print(f"   ✅ 存在します")
        try:
            content = elo_file.read_text(encoding="utf-8")
            import json
            data = json.loads(content)
            print(f"   📊 内容: {len(data)}個のELOレーティング")
            for mini_id, elo in list(data.items())[:5]:  # 最初の5個だけ表示
                print(f"      - {mini_id}: {elo}")
        except Exception as e:
            print(f"   ⚠️  読み込みエラー: {e}")
    else:
        print(f"   ❌ 存在しません（初期化が必要）")
    
    print(f"\n📄 相性ファイル:")
    print(f"   {synergy_file.resolve()}")
    if synergy_file.exists():
        print(f"   ✅ 存在します")
        try:
            content = synergy_file.read_text(encoding="utf-8")
            import json
            data = json.loads(content)
            print(f"   📊 内容: {len(data)}個のMini間相性")
            count = 0
            for mini_id_1, synergies in data.items():
                for mini_id_2, synergy in synergies.items():
                    if count < 5:  # 最初の5個だけ表示
                        print(f"      - {mini_id_1} ↔ {mini_id_2}: {synergy}")
                        count += 1
        except Exception as e:
            print(f"   ⚠️  読み込みエラー: {e}")
    else:
        print(f"   ❌ 存在しません（初期化が必要）")
    
    print("\n" + "=" * 60)
    
    # プロジェクト内の他のELO/synergyファイルも検索
    print("\n🔍 プロジェクト内の他のELO/synergyファイルを検索中...")
    project_root = Path(__file__).resolve().parent.parent.parent.parent
    
    elo_files = list(project_root.rglob("*elo*.json"))
    synergy_files = list(project_root.rglob("*synergy*.json"))
    
    if elo_files:
        print(f"\n📄 見つかったELOファイル ({len(elo_files)}個):")
        for f in elo_files:
            print(f"   - {f.relative_to(project_root)}")
    
    if synergy_files:
        print(f"\n📄 見つかった相性ファイル ({len(synergy_files)}個):")
        for f in synergy_files:
            print(f"   - {f.relative_to(project_root)}")
    
    if not elo_files and not synergy_files:
        print("   ℹ️  他のファイルは見つかりませんでした")


if __name__ == "__main__":
    check_rules_files()







