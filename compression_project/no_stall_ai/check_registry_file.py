"""
パターンレジストリファイルの件数を確認
"""
import json
from pathlib import Path

def check_registry_file():
    """パターンレジストリファイルの件数を確認"""
    registry_file = Path("pattern_registry.json")
    
    if not registry_file.exists():
        print("\nパターンレジストリファイルが見つかりません")
        return
    
    with open(registry_file, "r", encoding="utf-8") as f:
        registry = json.load(f)
    
    total_count = len(registry)
    good_count = sum(1 for p in registry.values() if p.get("is_good_pattern", False))
    
    print(f"\n=== [パターンレジストリファイルの確認] ===")
    print(f"ファイル: {registry_file}")
    print(f"全パターン数: {total_count}件")
    print(f"GoodPattern数: {good_count}件")
    
    if total_count != 4:
        print(f"\n[OK] パターンレジストリファイルの件数が4以外になりました！ ({total_count}件)")
    else:
        print(f"\n[NG] パターンレジストリファイルの件数がまだ4件です")
    
    if good_count > 4:
        print(f"[OK] GoodPattern数が4以上になりました！ ({good_count}件)")
    else:
        print(f"[WARN] GoodPattern数はまだ{good_count}件です")

if __name__ == "__main__":
    check_registry_file()

