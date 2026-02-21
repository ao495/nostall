"""
test_pattern_extraction.py
成功パターン抽出のテスト
"""
import json
from pathlib import Path
from no_stall.pdca_pattern_integration import PDCAPatternIntegrator

exec_path = Path("logs/pdca/execution.jsonl")
eval_path = Path("logs/pdca/evaluation.jsonl")
imp_path = Path("logs/pdca/improvement.jsonl")

execs = []
for line in exec_path.read_text(encoding="utf-8").strip().split("\n"):
    if line.strip():
        try:
            execs.append(json.loads(line))
        except:
            pass

evals = []
for line in eval_path.read_text(encoding="utf-8").strip().split("\n"):
    if line.strip():
        try:
            evals.append(json.loads(line))
        except:
            pass

imps = []
if imp_path.exists():
    for line in imp_path.read_text(encoding="utf-8").strip().split("\n"):
        if line.strip():
            try:
                imps.append(json.loads(line))
            except:
                pass

print(f"[読み込み] Execution: {len(execs)}件")
print(f"[読み込み] Evaluation: {len(evals)}件")
print(f"[読み込み] Improvement: {len(imps)}件\n")

integrator = PDCAPatternIntegrator()

# 成功パターンを抽出
success = integrator.extract_success_patterns(execs, evals, n=len(execs))
print(f"[抽出] 成功パターン候補: {len(success)}件\n")

if success:
    print("[成功パターン詳細]")
    for i, p in enumerate(success[:10], 1):
        seq = " -> ".join(p["step_sequence"])
        print(f"  {i}. {seq}")
        print(f"     commander: {p['commander']}, score: {p['score']:.3f}")
        print(f"     residual: {p['residual']:.4f}, route_role_match: {p.get('route_role_match_score', 1.0):.3f}")
else:
    print("[INFO] 成功パターンが抽出されませんでした")

# パターン登録を実行
print("\n[実行] パターン登録を実行...")
result = integrator.register_patterns_from_pdca(execs, evals, imps)

if result.get("status") == "ok":
    print(f"\n[SUCCESS] パターン登録完了！")
    print(f"  GoodPattern: {result.get('registered_good', 0)}件")
    print(f"  BADPattern: {result.get('registered_bad', 0)}件")
    
    # Pattern Registryを確認
    registry_path = Path("pattern_registry.json")
    if registry_path.exists():
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        good_patterns = [p for p in registry.values() if p.get("is_good_pattern", False)]
        print(f"\n[Pattern Registry]")
        print(f"  総パターン数: {len(registry)}")
        print(f"  GoodPattern数: {len(good_patterns)}")
        
        if good_patterns:
            print(f"\n[GoodPattern一覧]")
            for i, pattern in enumerate(good_patterns[:5], 1):
                seq = " -> ".join(pattern.get("step_sequence", []))
                print(f"  {i}. {seq}")
                print(f"     success_rate: {pattern.get('success_rate', 0.0):.3f}")



