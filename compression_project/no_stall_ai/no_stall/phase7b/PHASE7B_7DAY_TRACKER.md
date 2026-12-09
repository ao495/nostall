# Phase 7B 7-Day Tracker: 毎日のチェックリスト

**Start Date:** 2026-05-27  
**Target:** 30 ± 5 executions over 7 days  
**Daily Goal:** 4-5 executions  

---

## Day 1: 2026-05-27 (Monday)

**Morning:**
- [ ] harness integration確認
- [ ] execution_log.jsonl が新規作成されたか
- [ ] First execution を実行

**Evening:**
- [ ] 本日実行数: _____ executions
- [ ] memo_2026-05-27.json が生成されたか
- [ ] memo の内容（observations）を確認

**Notes:**

---

## Day 2: 2026-05-28 (Tuesday)

**Morning:**
- [ ] execution_log.jsonl の行数: _____ lines
- [ ] 本日は Day 1 から何件増えたか

**Evening:**
- [ ] 本日実行数: _____ executions
- [ ] 累計: _____ executions
- [ ] memo が生成されたか
- [ ] trust status の分布が見え始めたか: Yes / No / Unknown

**Notes:**

---

## Day 3: 2026-05-29 (Wednesday)

**Morning:**
- [ ] execution_log.jsonl の行数: _____ lines

**Evening:**
- [ ] 本日実行数: _____ executions
- [ ] 累計: _____ executions (目標: 12-15)
- [ ] memo を確認

**Signal Observations:**
- [ ] pressure が増減しているか見えているか: Yes / No
- [ ] WATCH status が出現しているか: Yes / No

**Notes:**

---

## Day 4: 2026-05-30 (Thursday)

**Morning:**
- [ ] execution_log.jsonl の行数: _____ lines
- [ ] 最新の memo で気づいたこと

**Evening:**
- [ ] 本日実行数: _____ executions
- [ ] 累計: _____ executions (目標: 16-20)

**Data Quality Check:**
- [ ] 各レコードに必須フィールドが全て入っているか spot check

**Sample Record:**
```json
{
  "execution_id": "_____",
  "task_info": {},
  "trust_phase": {
    "trust_status_before": "_____",
    "trust_status_after": "_____"
  },
  "operational_metrics": {
    "pressure_score_before": _____,
    "pressure_score_after": _____
  }
}
```

**Notes:**

---

## Day 5: 2026-05-31 (Friday)

**Morning:**
- [ ] execution_log.jsonl の行数: _____ lines

**Evening:**
- [ ] 本日実行数: _____ executions
- [ ] 累計: _____ executions (目標: 20-25)

**Interim Analysis:**
```python
# Quick pressure check
import json
with open("no_stall/phase7b/execution_log.jsonl") as f:
    execs = [json.loads(line) for line in f]
pressures = [e["operational_metrics"]["pressure_score_after"] for e in execs]
print(f"Pressure range: {min(pressures):.2f} ~ {max(pressures):.2f}")
print(f"Average: {sum(pressures)/len(pressures):.2f}")
```

Pressure distribution impression:
- [ ] Healthy (multiple values)
- [ ] Suspicious (all same)
- [ ] Abnormal (< 0 or > 1)

**Notes:**

---

## Day 6: 2026-06-01 (Saturday)

**Morning:**
- [ ] execution_log.jsonl の行数: _____ lines

**Evening:**
- [ ] 本日実行数: _____ executions
- [ ] 累計: _____ executions (目標: 24-30)
- [ ] memo が生成されたか

**Weekly Summary Prep:**
```bash
ls -la no_stall/phase7b/daily_memos/
# Should see 6 memo files
```

**Notes:**

---

## Day 7: 2026-06-02 (Sunday)

**Morning:**
- [ ] execution_log.jsonl の行数: _____ lines
- [ ] 最終チェック開始準備

**Evening - MINI REVIEW 実施:**

### Checklist 1: Data Completeness
```bash
wc -l no_stall/phase7b/execution_log.jsonl
```
Result: _____ lines  
Expected: 25-35  
Status: [ ] PASS [ ] FAIL

### Checklist 2: Pressure Distribution
```python
import json
with open("no_stall/phase7b/execution_log.jsonl") as f:
    execs = [json.loads(line) for line in f]
pressures = [e["operational_metrics"]["pressure_score_after"] for e in execs]
print(f"Mean: {sum(pressures)/len(pressures):.2f}")
print(f"Std: {(sum((x-sum(pressures)/len(pressures))**2 for x in pressures)/len(pressures))**0.5:.2f}")
print(f"Range: {min(pressures):.2f} ~ {max(pressures):.2f}")
```
Status: [ ] PASS [ ] FAIL  
Notes: _______________

### Checklist 3: Trust Status Transitions
```python
status_dist = {}
for e in execs:
    s = e["trust_phase"]["trust_status_after"]
    status_dist[s] = status_dist.get(s, 0) + 1
print(status_dist)
```
Result:
- TRUSTED: _____ (expect 50-70%)
- WATCH: _____ (expect 20-40%)
- REVIEW: _____ (expect 5-15%)
- UNTRUST: _____ (expect 0-5%)

Status: [ ] PASS [ ] FAIL

### Checklist 4: Rollback Events
```python
rollbacks = sum(1 for e in execs if e["rollback_phase"]["rollback_triggered"])
print(f"Rollbacks: {rollbacks}")
```
Result: _____ cases  
Status: [ ] PASS (≥1) [ ] OK (0, but acceptable) [ ] FAIL

### Checklist 5: Recovery Cases
```python
recoveries = [e for e in execs 
              if e["trust_phase"]["trust_status_before"] in ["WATCH", "REVIEW"]
              and e["trust_phase"]["trust_status_after"] == "TRUSTED"]
print(f"Recovery cases: {len(recoveries)}")
```
Result: _____ cases  
Status: [ ] PASS (≥1) [ ] OK (0, but acceptable)

### Checklist 6: Daily Memos
```bash
ls no_stall/phase7b/daily_memos/ | wc -l
```
Result: _____ memo files  
Expected: 6-7  
Status: [ ] PASS [ ] FAIL

### Checklist 7: Weekly Summary
```bash
ls no_stall/phase7b/weekly_summaries/
```
Result: [ ] summary exists [ ] summary missing  
Status: [ ] PASS [ ] FAIL

---

## Summary Sheet (Fill after Day 7)

**Total Executions:** _____  
**Success Rate:** _____ (expected: ≥ 80%)  
**Data Quality:** [ ] Excellent [ ] Good [ ] Needs Work

**Overall Status:**
- [ ] ALL CHECKS PASS → Proceed to 100-execution collection
- [ ] SOME CHECKS FAIL → Investigate and fix, then retest 3-5 days
- [ ] CRITICAL FAILURE → Deep review required

**Issues Found:**
1. _________________
2. _________________
3. _________________

**Next Steps:**
```
If PASS:
→ 本格 100 executions 収集開始
→ Start date: 2026-06-03

If FAIL:
→ Issue investigation
→ Retest target: 2026-06-05 or 2026-06-06

If CRITICAL:
→ Code review meeting
→ Design discussion required
```

---

## Key Reminders

- **毎日のメモ生成を忘れずに** (夕方 18:00 推奨)
- **記録途中でいじらない** (7日間は計測モード、分析は後)
- **30 executions は「十分」ではなく「テスト量」**
- **NG が出ても正常** (早期発見が目的)

---

**Status:** Ready for 7-day mini-review tracking.
