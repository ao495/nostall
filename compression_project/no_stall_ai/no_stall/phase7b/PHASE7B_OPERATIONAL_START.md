# Phase 7B Operational Start: 7日間 / 30 Executions ミニレビュー

## 目的

Phase 7B の計測器が正常に動作することを確認。
- 実装の問題 (バグ、欠損) を検出
- データ品質を評価
- 100 executions の本格収集前に校正

**Not:** 本番データ分析  
**But:** 計測システムの動作確認

---

## ステップ 1: 統合と起動 (Now)

### 1-1. 実行ループへの統合

あなたの NoStall メイン実行ループで：

```python
from no_stall.phase7b.phase7b_execution_harness_v01 import Phase7BExecutionHarness

# 初期化（1回）
harness = Phase7BExecutionHarness("no_stall/phase7b")

# メイン実行ループ内
for pattern in patterns:
    # ... 通常の NoStall 実行 ...
    
    # 実行完了後に記録
    exec_id = harness.record_execution(
        pattern=pattern,
        recommendation_type=recommendation_type,
        confidence=confidence,
        approval_decision=approval_decision,
        approved_by=approved_by,
        executed=executed,
        success=success,
        duration_seconds=duration,
    )
    print(f"Recorded: {exec_id}")
```

### 1-2. スケジュール設定

**毎日（5分）:**
```
18:00 (or end of work day)
→ harness.generate_daily_memo()
```

**毎週（30分）:**
```
金曜日 17:00
→ harness.generate_weekly_summary("YYYY-MM-DD")
```

### 1-3. ベースライン記録

実行開始時に以下を記録：

```
Start Date: 2026-05-27
Target: 30 executions over 7 days
Phase 7B Version: telemetry_recorder_v01.py
Harness Version: phase7b_execution_harness_v01.py
```

---

## ステップ 2: 日常運用（7日間）

### 毎日のチェックリスト

**朝（起動時）:**
- [ ] execution_log.jsonl が存在するか確認
- [ ] 昨日のメモが生成されたか確認

**夕方（実行完了後）:**
- [ ] 本日の execution_count を数える
- [ ] 目標：1日 4-5 executions
- [ ] memo を生成
- [ ] memo に目立つパターンをメモ

**週末（金曜夜）:**
- [ ] 週サマリーを生成
- [ ] metrics を眺める

### 予想される状態

```
Day 1-2: 4-5 executions/day (8-10 total)
         → memo 初期化フェーズ

Day 3-4: 4-5 executions/day (16-20 total)
         → パターンが見え始める段階

Day 5-7: 4-5 executions/day (28-35 total)
         → 初期分析対象

目標ライン: 30 ± 5 executions
```

---

## ステップ 3: 7日後のミニレビュー

**日付:** 2026-06-02 (Day 7)

### チェック項目 1: データ完全性

**何を見るか:**
```
execution_log.jsonl のレコード数 = ?
期待値: 28-35
```

**見方:**
```bash
wc -l no_stall/phase7b/execution_log.jsonl
```

**合格基準:**
- [ ] 記録数 ≥ 25
- [ ] 欠損率 < 10%

**NG の場合:**
- integration point を確認
- harness.record_execution() が呼ばれているか
- 例外が発生していないか

---

### チェック項目 2: Pressure Distribution

**何を見るか:**
```json
{
  "avg_pressure": 0.35,
  "max_pressure": 0.58,
  "min_pressure": 0.12,
  "pressure_std": 0.14
}
```

**見方:**
```python
import json

with open("no_stall/phase7b/execution_log.jsonl") as f:
    execs = [json.loads(line) for line in f]
    
pressures = [e["operational_metrics"]["pressure_score_after"] for e in execs]
print(f"Mean: {sum(pressures)/len(pressures):.2f}")
print(f"Max: {max(pressures):.2f}")
print(f"Min: {min(pressures):.2f}")
print(f"Std: {(sum((x - sum(pressures)/len(pressures))**2 for x in pressures) / len(pressures))**0.5:.2f}")
```

**合格基準:**
- [ ] 分布が単峰（1 つのモード）
- [ ] std > 0.05 （多様性がある）
- [ ] 全て 0.0-1.0 の範囲

**NG の場合:**
- 全部同じ値 → 計測ロジックの問題
- 異常値（< 0 or > 1） → データバリデーション必要

---

### チェック項目 3: Trust Status Transitions

**何を見るか:**
```
TRUSTED: 18 cases
WATCH: 8 cases
REVIEW: 4 cases
UNTRUST: 0 cases
```

**見方:**
```python
import json

with open("no_stall/phase7b/execution_log.jsonl") as f:
    execs = [json.loads(line) for line in f]

status_dist = {}
for e in execs:
    status = e["trust_phase"]["trust_status_after"]
    status_dist[status] = status_dist.get(status, 0) + 1

print(status_dist)
```

**合格基準:**
- [ ] TRUSTED が最多（50-70%）
- [ ] WATCH が出現（20-40%）
- [ ] REVIEW が稀（5-15%）
- [ ] 少なくとも 3 種類以上のステータスが出現

**NG の場合:**
- TRUSTED のみ → trust decay 機能が動作していない
- UNTRUST が頻出 → threshold が低すぎる

---

### チェック項目 4: Rollback Events

**何を見るか:**
```
Rollback triggered: 1-3 cases
Expected: > 0
```

**見方:**
```python
import json

with open("no_stall/phase7b/execution_log.jsonl") as f:
    execs = [json.loads(line) for line in f]

rollbacks = sum(1 for e in execs if e["rollback_phase"]["rollback_triggered"])
print(f"Rollbacks: {rollbacks}")
```

**合格基準:**
- [ ] 最低 1 件以上の rollback が発生

**NG の場合:**
- 0 件 → degradation が発生していない（正常な場合も多い）
  - この場合は OK、ただし note として記録

---

### チェック項目 5: Near-Failure Recovery Cases

**何を見るか:**
```
Cases where:
  1. WATCH/REVIEW に escalate
  2. その後 TRUSTED に recovery
  
Expected: > 0
```

**見方:**
```python
import json

with open("no_stall/phase7b/execution_log.jsonl") as f:
    execs = [json.loads(line) for line in f]

recovery_cases = [
    e for e in execs
    if e["trust_phase"]["trust_status_before"] in ["WATCH", "REVIEW"]
    and e["trust_phase"]["trust_status_after"] == "TRUSTED"
]
print(f"Recovery cases: {len(recovery_cases)}")
```

**合格基準:**
- [ ] ≥ 1 recovery case が出現

**NG の場合:**
- 0 件 → OK（degradation 自体が少ない場合）
  - 或いは degradation から recovery がない
  - note に記録して継続観察

---

### チェック項目 6: Daily Memos 生成状況

**何を見るか:**
```
no_stall/phase7b/daily_memos/
  memo_2026-05-27.json
  memo_2026-05-28.json
  memo_2026-05-29.json
  ...
```

**見方:**
```bash
ls -la no_stall/phase7b/daily_memos/
```

**合格基準:**
- [ ] 7日分のメモが存在（or 稼働日数分）
- [ ] 各メモに observations, questions, signals_firing が含まれる

**NG の場合:**
- メモが生成されていない → harness.generate_daily_memo() を確認
- メモが空 → observations 生成ロジック確認

---

### チェック項目 7: Weekly Summary 生成状況

**何を見るか:**
```
no_stall/phase7b/weekly_summaries/
  summary_2026-05-27.json
```

**見方:**
```bash
cat no_stall/phase7b/weekly_summaries/summary_2026-05-27.json | jq '.metrics'
```

**合格基準:**
- [ ] summary が生成されている
- [ ] metrics に: avg_pressure, max_pressure, trust_distribution, rollback_count, timeout_count

**NG の場合:**
- summary が生成されていない → harness.generate_weekly_summary() 確認
- metrics が不完全 → WeeklyOperationalSummary クラスの compute メソッド確認

---

## ステップ 4: ミニレビュー結果と Next Action

### 全チェックが Green ✓

```
合格条件: チェック 1-3 が全て合格
         チェック 4-7 は best-effort
```

**Next:**
- → Full 100 execution collection に進む
- Phase 7B を normal mode に切り替え
- 約 2-3 週間の本格収集開始

### 部分的に Orange ⚠

例：チェック 2 (Pressure Distribution) が異常値を示した

**Next:**
- 該当チェックを詳細調査
- 問題の原因を特定（実装 vs データ品質）
- 修正 or workaround を決定
- 修正後 3-5 日の再テスト

### 大きなエラーが Red ✗

例：チェック 1 (データ完全性) が < 10 executions

**Next:**
- integration point の完全レビュー
- harness initialization の確認
- exception handling の確認
- Phase 7C コード変更の影響確認
- 修正後、再度 7 日テスト

---

## ミニレビュー結果ドキュメント

7 日後に以下を記録：

```markdown
# Phase 7B Mini Review (2026-05-27 ~ 2026-06-02)

## Summary
- Total executions: 32
- Data quality: OK
- Issues found: None

## Checklist Results
- [x] Data completeness (32/30 ✓)
- [x] Pressure distribution (std=0.14 ✓)
- [x] Trust transitions (TRUSTED 65%, WATCH 30%, REVIEW 5% ✓)
- [x] Rollback events (2 cases ✓)
- [x] Recovery cases (1 case ✓)
- [x] Daily memos (7/7 ✓)
- [x] Weekly summary (1/1 ✓)

## Observations
- Pressure shows healthy distribution
- Trust decay working as expected
- Recovery mechanism effective

## Next Steps
→ Proceed to full 100-execution collection
→ Start 2026-06-03
```

---

## Key Points

### 計測器チェックの本質

```
「100 executions 集める前に、
 計測装置が正常か確認する」
```

- データが記録されているか
- 記録されたデータが正しい形式か
- 統計量が妥当か

### 期待値の設定

```
30 executions は「十分なサンプル」ではなく
「計測装置の動作確認」
```

30 で見ているのは：
- ✓ 機能の有無
- ✓ データ形式の正確さ
- ✓ 基本的な分布の形

見ていないのは：
- ✗ 統計的有意性
- ✗ 長期トレンド
- ✗ 最終的な信頼度

---

## タイムライン

```
2026-05-27 (Day 1): 統合開始、初期実行
2026-05-28-30 (Day 2-4): 日常実行 + memo 生成
2026-05-31-06-01 (Day 5-6): 継続
2026-06-02 (Day 7): ミニレビュー実施
2026-06-03 (Day 8): Next action 決定
```

---

## Summary

Phase 7B は計測器フェーズ。

7 日間は「**計測器が動くか試す期間**」です。

```
Day 1-7:   Instrument check (30 executions)
           ↓
Pass?  →   Start 100-execution collection
Fail?  →   Fix, then retest 3-5 days
```

この 7 日で「計測器を信頼できる状態」に持っていきます。

その後の 100 executions は「**計測器が正常なまま、データを貯める**」フェーズです。

---

**Status:** Phase 7B Operational Start ready. Begin integration and 7-day mini-review.
