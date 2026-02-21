"""
verify_pattern_registry.py
Pattern Registryの詳細検証スクリプト

成功パターンが独立登録されているか、GoodPatternとしてマークされているかを確認
"""
import json
from pathlib import Path

registry_path = Path("pattern_registry.json")
if not registry_path.exists():
    print("[ERROR] pattern_registry.jsonが見つかりません")
    exit(1)

registry = json.loads(registry_path.read_text(encoding="utf-8"))

print("="*70)
print("[検証] Pattern Registry 詳細検証")
print("="*70)
print(f"\n登録パターン数: {len(registry)}\n")

# パターンを分類
bad_patterns = []
good_patterns = []
success_marked_patterns = []  # [success] suffix付き
normal_patterns = []

for hash_key, pattern in registry.items():
    seq = pattern.get("step_sequence", [])
    seq_str = " -> ".join(seq) if seq else "N/A"
    success_rate = pattern.get("success_rate", 0.0)
    execution_count = pattern.get("execution_count", 0)
    is_good = pattern.get("is_good_pattern", False)
    source = pattern.get("metadata", {}).get("source", "unknown")
    
    # [success] suffixがあるかチェック
    has_success_suffix = any("[success]" in str(s) for s in seq)
    
    if is_good:
        good_patterns.append({
            "hash": hash_key,
            "sequence": seq_str,
            "success_rate": success_rate,
            "execution_count": execution_count,
            "has_success_suffix": has_success_suffix,
            "source": source,
        })
    
    if has_success_suffix:
        success_marked_patterns.append({
            "hash": hash_key,
            "sequence": seq_str,
            "success_rate": success_rate,
            "execution_count": execution_count,
            "is_good": is_good,
            "source": source,
        })
    
    if success_rate < 0.3:
        bad_patterns.append({
            "hash": hash_key,
            "sequence": seq_str,
            "success_rate": success_rate,
            "execution_count": execution_count,
            "is_good": is_good,
            "has_success_suffix": has_success_suffix,
        })
    else:
        normal_patterns.append({
            "hash": hash_key,
            "sequence": seq_str,
            "success_rate": success_rate,
            "execution_count": execution_count,
            "is_good": is_good,
            "has_success_suffix": has_success_suffix,
        })

print(f"[分類結果]")
print(f"  GoodPattern: {len(good_patterns)}件")
print(f"  [success] suffix付き: {len(success_marked_patterns)}件")
print(f"  BADPattern (success_rate < 0.3): {len(bad_patterns)}件")
print(f"  通常パターン (success_rate >= 0.3): {len(normal_patterns)}件")
print()

# GoodPatternの詳細
if good_patterns:
    print("="*70)
    print("[SUCCESS] GoodPattern一覧")
    print("="*70)
    for i, p in enumerate(good_patterns, 1):
        print(f"\n{i}. {p['sequence']}")
        print(f"   hash: {p['hash'][:16]}...")
        print(f"   success_rate: {p['success_rate']:.3f}")
        print(f"   execution_count: {p['execution_count']}")
        print(f"   [success] suffix: {p['has_success_suffix']}")
        print(f"   source: {p['source']}")
else:
    print("="*70)
    print("[INFO] GoodPatternはまだ生成されていません")
    print("="*70)

# [success] suffix付きパターンの詳細
if success_marked_patterns:
    print("\n" + "="*70)
    print("[検証] [success] suffix付きパターン")
    print("="*70)
    for i, p in enumerate(success_marked_patterns, 1):
        print(f"\n{i}. {p['sequence']}")
        print(f"   hash: {p['hash'][:16]}...")
        print(f"   success_rate: {p['success_rate']:.3f}")
        print(f"   execution_count: {p['execution_count']}")
        print(f"   is_good_pattern: {p['is_good']}")
        print(f"   source: {p['source']}")
        if p['success_rate'] > 0.3 and not p['is_good']:
            print(f"   ⚠️ 問題: success_rate > 0.3 なのに is_good_pattern=False")
        elif p['success_rate'] <= 0.3:
            print(f"   ⚠️ 問題: success_rate <= 0.3 のため GoodPattern条件を満たしていない")
else:
    print("\n[INFO] [success] suffix付きパターンが見つかりません")
    print("（成功パターンが独立登録されていない可能性があります）")

# BADPatternの詳細（最初の5件）
if bad_patterns:
    print("\n" + "="*70)
    print(f"[検証] BADPattern一覧（最初の5件）")
    print("="*70)
    for i, p in enumerate(bad_patterns[:5], 1):
        print(f"\n{i}. {p['sequence']}")
        print(f"   hash: {p['hash'][:16]}...")
        print(f"   success_rate: {p['success_rate']:.3f}")
        print(f"   execution_count: {p['execution_count']}")
        print(f"   is_good_pattern: {p['is_good']}")
        print(f"   [success] suffix: {p['has_success_suffix']}")
        if p['has_success_suffix']:
            print(f"   ⚠️ 問題: [success] suffixがあるのにBADPattern扱い")

# 問題点の要約
print("\n" + "="*70)
print("[問題点の要約]")
print("="*70)

issues = []

if len(good_patterns) == 0:
    issues.append("[ERROR] GoodPatternが1件も生成されていません")

if len(success_marked_patterns) == 0:
    issues.append("[ERROR] [success] suffix付きパターンが1件もありません（独立登録が機能していない可能性）")
else:
    unmarked_success = [p for p in success_marked_patterns if p['success_rate'] > 0.3 and not p['is_good']]
    if unmarked_success:
        issues.append(f"[WARNING] [success] suffix付きで success_rate > 0.3 なのに GoodPattern マークされていない: {len(unmarked_success)}件")

bad_with_success = [p for p in bad_patterns if p['has_success_suffix']]
if bad_with_success:
    issues.append(f"[WARNING] [success] suffixがあるのにBADPattern扱い: {len(bad_with_success)}件")

if not issues:
    print("✅ 問題点は見つかりませんでした")
else:
    for issue in issues:
        print(f"  {issue}")

print()

