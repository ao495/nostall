# Mini Civilization Observation Cycle - Gen-2 Phase 1

## 概要

このスクリプトは「第2サイクルの観測値」を収集します。以下の情報を出力します：

- `flow_delta_history` - フロー変化の履歴
- `redundancy` - 冗長性メトリクス
- `dependency_graph_status` - 依存グラフとサイクル検出
- `api_disappear_candidates` - API 消失候補
- XP エントリ（flow_delta 含む）

## 実行手順

### 1. NoStall の再起動確認

```powershell
# 現在のプロセスが生きているか確認
Get-Process python | Select-Object Name, Id, StartTime
```

### 2. 観測サイクルを実行

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai
python run_observation_cycle.py
```

### 3. 出力内容を確認

以下の情報が表示されます：

```
[Gen-2 Observation] Starting cycle...
============================================================

[Phase] Running run_parallel_phase()...
[Phase] Result: ...

[Metrics] Capturing flow snapshot...
[Flow] Snapshot: {...}

[Metrics] Computing redundancy...
[Redundancy] {...}

[Metrics] Estimating evolution delta...
[Delta] {...}

[Dependency] Building dependency graph...
[Dependency] Nodes: X | Edges: Y

[Dependency] Detecting cycles...
[Cycle] ...

[State] Marking API disappear candidates...
[Disappear] {...}

[XP] Recording observation as XP entry...
[XP] Entry recorded: {...}

[History] Loading flow_delta_history...
[Flow History] Entries: X
{...}

============================================================
[Gen-2 Observation] Cycle complete!
```

## 出力例

### flow_delta_history
```json
[
  {
    "timestamp": 1704067200,
    "sigma_drift": 0.05,
    "evolution_rate": 0.2,
    "phase_delta": {"clarify": 0.1, "draft": 0.15, ...}
  }
]
```

### redundancy
```json
{
  "model_weights": 0.85,
  "phase_weights": 0.92,
  "avg": 0.88,
  "status": "healthy"
}
```

### dependency_graph_status
```
Nodes: 12 | Edges: 24
[Cycle] None detected
```

### api_disappear_candidates
```json
{
  "candidates": [...],
  "threshold": 0.3,
  "count": 2
}
```

### XP Entry
```json
{
  "event_id": "gen2_observation_cycle",
  "phase": "observation",
  "flow_delta": {...},
  "redundancy": {...},
  "cycle_detected": false,
  "xp": {
    "anticipation": 0.88,
    "stability": 0.05,
    "coherence": 0.12
  }
}
```

## 次のステップ

このスクリプトを実行して、出力内容を全部貼ってください。以下の項目を確認します：

1. ✅ flow_delta_history の最新エントリ
2. ✅ redundancy の値と status
3. ✅ Cycle 検出の有無
4. ✅ api_disappear_candidates の内容
5. ✅ XP エントリの xp 値

この情報から、第2サイクルの「Mini Civilization の状態」が確定します。
