# Gen-7 Selection Mechanism Diagnostic

## 現象：Population explosion without selection

```
Generations:     Gen-7 ... Gen-13
Population:      638 → 3575 (5.6倍増)
Mutations/cycle: 222→768 (高加速)
Retirements:     0 (常に)
Confidence Δ:    +0.0000 (更新されない)
```

## 根本原因分析

### 問題1：Confidence updates が固定値

- Mutations created: 394 (Gen-7以降固定)
- つまり、confidence updated of **same 394 laws** が毎世代
- 新しい laws には confidence update が apply されない
- すべての high-performers が produce children

### 問題2：Retirements criteria が満たされない

Retirement条件（[gen7_law_evolver.py](gen7_law_evolver.py#L200-L215)）:
```python
# Rule 1: Applied 10+ times AND success_rate < 20%
if total_apps >= 10 and success_rate < 0.20:
    return True, "Low success rate..."

# Rule 2: Very low confidence
if confidence < 0.3 and total_apps >= 5:
    return True, "Very low confidence..."

# Rule 3: Never applied
if total_apps == 0 and len(evidence_cycles) >= 10:
    return True, "Never successfully applied..."
```

**現在：**
- total_apps は **application_log からのみ取得** (=50)
- Gen-7以降の新しい laws は total_apps = 0
- confidence は初期値のまま（≥0.3）
- Rule 3 は「evidence_cycles >= 10」が条件 → 古い laws のみ対象

**結論：Gen-7以降のすべての laws が retirement criteria を満たさず。**

## 設計上の問題

Gen-7 mutation mechanism は：
1. High-confidence laws から多くの mutations を生成 ✓
2. Mutations には「親の 85%」の confidence を付与 ✓
3. ただし、Gen-6 の law_application_tracker data が限定的（50 apps）
   → success_rate の accuracy が低い
   → confidence update formula `0.7 * old + 0.3 * success_rate` が効かない

## 修正案

### Option A：Retirement criteria を緩和
- Gen-7以降の laws でも、confidence < 0.5 なら retirement 対象に

### Option B：Success-rate data を拡充
- Gen-6 applications を増やす（現在50 → 100+）
- 実際の law application feedback を増加

### Option C：Mutation rate を throttle
- High-confidence parents からの mutation 生成率を抑制
- Population growth を制限

## 推奨

**Stop and recalibrate**

- 現在 population=3575（初期 33 の 108 倍）
- これ以上 cycles を回しても「進化」ではなく「膨張」
- Gen-7 の selection mechanism を修正してから再開
