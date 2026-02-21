# NoStall文明 10世代進化ロードマップ v1.0

## Summary
- 目的: NoStall を「自己学習・自己修復・自己進化」する文明OSへ段階的に進化させる。
- 中核ループ: `探索 -> 統合 -> 注入 -> 評価 -> 修復 -> 政策更新`。
- 前提: `parallel v0.5.1`（semantic integration tree / history / dashboard）が稼働済み。

## Civilization KPI（Civ-Scalar）
文明全体の進化判定を 0-1 で統一する。

- `drift_avg`
- `merge_density`
- `std_stability`
- `concept_reuse_rate`
- `policy_autonomy_level`
- `heal_success_rate`

### CivScore（例）
```text
CivScore =
  0.20*(1-drift_avg) +
  0.20*merge_density +
  0.15*(1-std_stability) +
  0.20*concept_reuse_rate +
  0.15*policy_autonomy_level +
  0.10*heal_success_rate
```

## Gen0-Gen10

### Gen0（現状）
- `parallel v0.5.1` 稼働。
- 日次ゲート: pipeline 完走 / dashboard 反映 / history 欠損ゼロ。

### Gen1（観測固定化）
- 7日/30日の時系列観測を標準化。
- 完了条件: 7日連続欠損ゼロ、誤警報率 < 10%。

### Gen2（自己調整初期化）
- threshold tuner（安全域つき）導入。
- 完了条件: 手動しきい値調整を週1以下。

### Gen3（代表概念安定化）
- representative claim の安定選抜（履歴安定度を加味）。
- 完了条件: 代表差し替え頻度 30%低減。

### Gen4（概念階層化）
- semantic integration tree を抽象階層へ昇格。
- 完了条件: 上位概念ノード再利用率 > 50%。

### Gen5（Knowledge Graph）
- claim=node / pattern=edge / lineage=edge属性を定義。
- 完了条件: 推論時グラフ参照成功率 > 90%。

### Gen6（Concept Injection）
- 推論Miniに top-k 概念注入。
- 完了条件: drift 平均 15%以上改善。

### Gen7（自己修復高度化）
- 異常時: `閾値再設定 + 概念再統合 + branch再重み付け` 自動実行。
- 完了条件: failure 後の次サイクル回復率 > 70%。

### Gen8（文明比較進化）
- multi-civilization winner 判定に gene/graph/trend を統合。
- 完了条件: winner confidence 低下イベントを半減。

### Gen9（メタ政策学習）
- policy 自体を世代学習。
- 完了条件: 手動 policy 更新をほぼ不要化。

### Gen10（Autonomous Coding Civilization）
- 30日無停止で品質指標が右肩上がり。
- 文明OSとしての運用安定性を獲得。

## Structural Phase Map（位相図）
Gen4-Gen6 で位相を監視し、統合タイミングを制御する。

- Phase A: 概念希薄（drift高）
- Phase B: 概念密度上昇（drift収束）
- Phase C: 概念統合（drift極小）
- Phase D: 概念飽和（drift再発の兆候）

### 運用ルール
- `Phase D` 検出時は統合を一時停止し、分岐探索を優先。
- `Phase B -> C` 遷移時に integration threshold を段階緩和。

## Constitution v0.1（文明憲法）
学習対象にせず固定で適用する。

1. 破壊より整合性を優先する  
2. drift 低減を常に善とする  
3. 成功率より安定性寄与を優先する  
4. 概念統合は飽和条件時のみ強化する  
5. rollback 可能性を常に保持する  
6. スコアより構造密度の増加を優先する  

## Operational Rules
1. 変更は小分けで `pytest + compileall + pipeline` を必須ゲート化する。  
2. 履歴JSONLは追記専用とし、欠損を即時アラート化する。  
3. しきい値変更は必ず理由をログ化する。  
4. 回帰時は1世代前設定へロールバック可能に保つ。  

## Versioning / Artifact
- 出力は世代ごとに `output/*_vXXX.*` を維持。
- 推奨アーティファクト:
  - `parallel_outputs_history_v05.jsonl`
  - `parallel_integration_tree_v051.json`
  - `convergence_*` 一式
  - `scheduler_dashboard.html`

## Next Action（推奨）
1. Gen1: 7日/30日の観測ゲートを CI に固定。  
2. Gen2: tuner の dry-run モードを先行実装。  
3. Gen4: tree から上位概念ノード生成を開始。  
