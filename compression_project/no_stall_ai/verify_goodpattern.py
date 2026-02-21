"""
verify_goodpattern.py
GoodPatternの状態を確認
"""
import json
from pathlib import Path

registry_path = Path("pattern_registry.json")
if not registry_path.exists():
    print("[ERROR] pattern_registry.jsonが見つかりません")
    exit(1)

registry = json.loads(registry_path.read_text(encoding="utf-8"))

print("="*70)
print("[確認] GoodPattern状態")
print("="*70)

good_patterns = []
for pattern in registry.values():
    if isinstance(pattern, dict) and pattern.get("is_good_pattern", False):
        good_patterns.append(pattern)

print(f"\nGoodPattern数: {len(good_patterns)}\n")

if good_patterns:
    print("[GoodPattern一覧]")
    for i, p in enumerate(good_patterns, 1):
        seq = p.get("step_sequence", [])
        seq_str = " -> ".join(seq) if isinstance(seq, list) else str(seq)
        print(f"\n{i}. {seq_str}")
        print(f"   success_rate: {p.get('success_rate', 0.0):.3f}")
        print(f"   execution_count: {p.get('execution_count', 0)}")
        print(f"   is_good_pattern: {p.get('is_good_pattern', False)}")
        
        # [success] suffixの確認
        has_success = any("[success]" in str(s) for s in (seq if isinstance(seq, list) else [seq]))
        print(f"   [success] suffix: {has_success}")
else:
    print("[INFO] GoodPatternが見つかりません")

print("\n" + "="*70)
print("[確認] ダッシュボードでの表示確認")
print("="*70)
print("\nブラウザで http://localhost:8501 にアクセスして、")
print("「8. Pattern Registry可視化」セクションを確認してください。")
print("\n確認ポイント:")
print("  ✅ パターン分類円グラフに「GoodPattern: 2件」が表示される")
print("  ✅ GoodPattern一覧に [success] suffix付きパターンが表示される")
print("  ✅ パターン成功率分布に success_rate=0.5 のパターンが表示される")



