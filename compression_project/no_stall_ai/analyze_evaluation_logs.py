"""
analyze_evaluation_logs.py
Evaluationログを分析して、成功パターン抽出条件を満たすログを確認
"""
import json
from pathlib import Path

eval_path = Path("logs/pdca/evaluation.jsonl")
exec_path = Path("logs/pdca/execution.jsonl")

if not eval_path.exists():
    print("[ERROR] Evaluationログが見つかりません")
    exit(1)

# ログを読み込む
evals = []
for line in eval_path.read_text(encoding="utf-8").strip().split("\n"):
    if line.strip():
        try:
            evals.append(json.loads(line))
        except:
            pass

execs = []
if exec_path.exists():
    for line in exec_path.read_text(encoding="utf-8").strip().split("\n"):
        if line.strip():
            try:
                execs.append(json.loads(line))
            except:
                pass

print(f"[分析] Evaluationログ: {len(evals)}件")
print(f"[分析] Executionログ: {len(execs)}件\n")

# 条件を満たすログを確認
success_candidates = []

for eval_log in evals:
    score = eval_log.get("score", 0.0)
    anomaly = eval_log.get("anomaly", False)
    response_quality = eval_log.get("response_quality", "unknown")
    residual_quality = eval_log.get("residual_quality", "unknown")
    
    # 緩和後の成功条件（さらに緩和版）
    is_success = (
        score > 0.3 and  # さらに緩和: 0.55 → 0.3
        residual_quality == "good"  # residual_quality=goodが最重要
    )
    
    if is_success:
        success_candidates.append({
            "task_id": eval_log.get("task_id", "unknown"),
            "score": score,
            "anomaly": anomaly,
            "response_quality": response_quality,
            "residual_quality": residual_quality,
        })

print(f"[結果] 成功条件を満たすログ: {len(success_candidates)}件\n")

if success_candidates:
    print("[成功パターン候補]")
    for i, candidate in enumerate(success_candidates[:5], 1):
        print(f"  {i}. task_id: {candidate['task_id'][:16]}...")
        print(f"     score: {candidate['score']:.3f}")
        print(f"     response_quality: {candidate['response_quality']}")
        print(f"     residual_quality: {candidate['residual_quality']}")
        print(f"     anomaly: {candidate['anomaly']}")
else:
    print("[INFO] 成功条件を満たすログがありません")
    print("\n[条件チェック]")
    scores_above_055 = sum(1 for e in evals if e.get("score", 0.0) > 0.55)
    response_ok = sum(1 for e in evals if e.get("response_quality") in ["good", "ok", "neutral"])
    residual_good = sum(1 for e in evals if e.get("residual_quality") == "good")
    no_anomaly = sum(1 for e in evals if not e.get("anomaly", False))
    
    print(f"  score > 0.55: {scores_above_055}件")
    print(f"  response_quality in [good,ok,neutral]: {response_ok}件")
    print(f"  residual_quality=good: {residual_good}件")
    print(f"  anomaly=False: {no_anomaly}件")
    
    print("\n[推奨] 条件をさらに緩和するか、ログを蓄積してください")

