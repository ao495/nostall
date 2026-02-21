"""
manual_pattern_extraction.py
PDCAログから手動でパターンを抽出・登録するスクリプト
"""
import json
from pathlib import Path
from no_stall.pdca_pattern_integration import PDCAPatternIntegrator

def main():
    print("="*60)
    print("[PDCA] Pattern Registry 手動生成スクリプト")
    print("="*60)
    
    # ログファイルのパス
    execution_path = Path("logs/pdca/execution.jsonl")
    evaluation_path = Path("logs/pdca/evaluation.jsonl")
    improvement_path = Path("logs/pdca/improvement.jsonl")
    
    # ログを読み込む
    execution_logs = []
    evaluation_logs = []
    improvement_logs = []
    
    if execution_path.exists():
        for line in execution_path.read_text(encoding="utf-8").strip().split("\n"):
            if line.strip():
                try:
                    execution_logs.append(json.loads(line))
                except:
                    pass
    
    if evaluation_path.exists():
        for line in evaluation_path.read_text(encoding="utf-8").strip().split("\n"):
            if line.strip():
                try:
                    evaluation_logs.append(json.loads(line))
                except:
                    pass
    
    if improvement_path.exists():
        for line in improvement_path.read_text(encoding="utf-8").strip().split("\n"):
            if line.strip():
                try:
                    improvement_logs.append(json.loads(line))
                except:
                    pass
    
    print(f"\n[読み込み] Execution: {len(execution_logs)}件")
    print(f"[読み込み] Evaluation: {len(evaluation_logs)}件")
    print(f"[読み込み] Improvement: {len(improvement_logs)}件")
    
    if len(execution_logs) == 0:
        print("[ERROR] Executionログが見つかりません")
        return
    
    # パターン抽出・登録を実行
    print("\n[実行] パターン抽出・登録を開始...")
    integrator = PDCAPatternIntegrator()
    
    result = integrator.register_patterns_from_pdca(
        execution_logs,
        evaluation_logs,
        improvement_logs
    )
    
    if result.get("status") == "ok":
        print(f"\n[SUCCESS] パターン登録完了！")
        print(f"  GoodPattern: {result.get('registered_good', 0)}件")
        print(f"  BADPattern: {result.get('registered_bad', 0)}件")
        
        # Commanderスキル曲線を表示
        skill_curves = integrator.get_commander_skill_curves(execution_logs, evaluation_logs)
        if skill_curves:
            print(f"\n[Commanderスキル曲線]")
            for commander, skills in skill_curves.items():
                print(f"  Commander {commander}:")
                for op, rate in skills.items():
                    print(f"    {op}: {rate:.1%}")
        
        # Pattern Registryファイルの確認
        registry_path = Path("pattern_registry.json")
        if registry_path.exists():
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            pattern_count = len(registry)
            good_count = sum(1 for p in registry.values() if p.get("is_good_pattern", False))
            print(f"\n[Pattern Registry]")
            print(f"  総パターン数: {pattern_count}")
            print(f"  GoodPattern数: {good_count}")
            
            # パターン例を表示
            if registry:
                print(f"\n[パターン例（最初の5つ）]")
                for i, (hash_key, pattern) in enumerate(list(registry.items())[:5]):
                    seq = pattern.get("step_sequence", [])
                    seq_str = " -> ".join(seq) if seq else "N/A"
                    print(f"  {i+1}. {hash_key[:8]}...: {seq_str}")
                    print(f"     success_rate={pattern.get('success_rate', 0.0):.3f}, "
                          f"is_good={pattern.get('is_good_pattern', False)}")
    else:
        print(f"\n[ERROR] パターン登録失敗: {result.get('message', 'unknown error')}")
    
    print("\n" + "="*60)

if __name__ == "__main__":
    main()



