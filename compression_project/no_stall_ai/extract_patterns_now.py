"""
パターン抽出スクリプト（502件時点）
"""
import json
from pathlib import Path
from no_stall.pattern_registry import PatternRegistry
from no_stall.pdca_pattern_integration import PDCAPatternIntegrator

def main():
    registry = PatternRegistry()
    integrator = PDCAPatternIntegrator()
    
    print("\n=== [パターン抽出実行] ===")
    
    # Executionログを読み込む
    execution_log_file = Path("logs/pdca/execution.jsonl")
    evaluation_log_file = Path("logs/pdca/evaluation.jsonl")
    improvement_log_file = Path("logs/pdca/improvement.jsonl")
    
    execution_logs = []
    if execution_log_file.exists():
        with open(execution_log_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    execution_logs.append(json.loads(line))
    
    evaluation_logs = []
    if evaluation_log_file.exists():
        with open(evaluation_log_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    evaluation_logs.append(json.loads(line))
    
    improvement_logs = []
    if improvement_log_file.exists():
        with open(improvement_log_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    improvement_logs.append(json.loads(line))
    
    print(f"Executionログ: {len(execution_logs)}件")
    print(f"Evaluationログ: {len(evaluation_logs)}件")
    print(f"Improvementログ: {len(improvement_logs)}件")
    
    # パターンを抽出して登録（統合メソッドを使用）
    print("\nパターンを抽出・登録中...")
    result = integrator.register_patterns_from_pdca(
        execution_logs, evaluation_logs, improvement_logs
    )
    
    print(f"登録されたGoodPattern: {result.get('registered_good', 0)}件")
    print(f"登録されたBADPattern: {result.get('registered_bad', 0)}件")
    
    good = registry.get_good_patterns()
    # BADPatternはpatternsから直接取得
    bad = [p for p in registry.patterns.values() if p.get('is_bad_pattern', False)]
    
    print(f"\n=== [パターン抽出結果] ===")
    print(f"GoodPattern: {len(good)}件")
    print(f"BADPattern: {len(bad)}件")
    print(f"総パターン数: {len(registry.patterns)}件")
    
    print(f"\n=== [GoodPattern候補（success_rate >= 0.18）] ===")
    candidates = [
        p for p in registry.patterns.values()
        if p.get('success_rate', 0) >= 0.18
        and not p.get('is_bad_pattern', False)
    ]
    candidates.sort(key=lambda x: x.get('success_rate', 0), reverse=True)
    
    if candidates:
        print(f"候補数: {len(candidates)}件")
        for i, p in enumerate(candidates[:10], 1):
            seq = p.get('step_sequence', 'N/A')
            rate = p.get('success_rate', 0)
            count = p.get('total_count', 0)
            print(f"{i}. {seq}")
            print(f"   success_rate: {rate:.3f}, execution_count: {count}")
    else:
        print("候補なし（success_rate ≥ 0.18のパターンがありません）")
    
    print(f"\n=== [上位パターン（execution_count順）] ===")
    top_exec = sorted(
        registry.patterns.values(),
        key=lambda x: x.get('total_count', 0),
        reverse=True
    )[:10]
    
    for i, p in enumerate(top_exec, 1):
        seq = p.get('step_sequence', 'N/A')
        count = p.get('total_count', 0)
        rate = p.get('success_rate', 0)
        is_good = p.get('is_good_pattern', False)
        is_bad = p.get('is_bad_pattern', False)
        status = "GOOD" if is_good else ("BAD" if is_bad else "候補")
        print(f"{i}. {seq}")
        print(f"   execution_count: {count}, success_rate: {rate:.3f}, status: {status}")
    
    print(f"\n=== [Clarify系パターンの分析] ===")
    clarify_patterns = [
        p for p in registry.patterns.values()
        if 'clarify' in str(p.get('step_sequence', '')).lower()
    ]
    if clarify_patterns:
        print(f"Clarify系パターン数: {len(clarify_patterns)}件")
        clarify_sorted = sorted(
            clarify_patterns,
            key=lambda x: x.get('success_rate', 0),
            reverse=True
        )[:5]
        for i, p in enumerate(clarify_sorted, 1):
            seq = p.get('step_sequence', 'N/A')
            rate = p.get('success_rate', 0)
            count = p.get('total_count', 0)
            print(f"{i}. {seq}")
            print(f"   success_rate: {rate:.3f}, execution_count: {count}")
    else:
        print("Clarify系パターンなし")

if __name__ == "__main__":
    main()

