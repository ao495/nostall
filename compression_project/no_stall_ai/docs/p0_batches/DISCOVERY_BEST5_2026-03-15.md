# DISCOVERY_BEST5_2026-03-15

## 0. 前提
- バッチID: `P0-batch-2026-03-15`
- 目的: 直近ログから「新しい発見」を法則と分離して記録する。

## 1. 新しい発見ベスト5
| 発見ID | 分析種別 | 観測された現象 | 新規性 | 信頼度 | なぜ重要か | どこに効くか | 根拠 | 反証条件 | 昇格先 | 昇格状態 | 次回検証 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DSC-001 | meaning | `success_rate` が高くても `total_operations=0` が発生する（空成功） | 高 | 高 | 成功率単独監視が誤解を生む | dashboard/運用判断 | `logs/factory_tests/integration_test_20251214_015510.json`, `docs/p0_batches/LOG_LAW_EXTRACTION_2026-03-15.md` | `total_operations=0` でも別の有効進捗指標が継続増加していれば空成功とは限らない | 監視候補, 法則候補 | promoted_to_law | 日次件数推移の継続観測 |
| DSC-002 | cause | 失敗後に retry 全救済されても失敗負債は残る | 高 | 中 | 回復力と根本不良の混同を防ぐ | alert/recovery | `artifacts/after_merge_heal.json`, `docs/p0_batches/LAW_LIST_V0_1_2026-03-15.md` | retry 救済後に短期再発率が有意に低下し、負債指標も同時改善するなら弱まる | 監視候補, 法則候補 | promoted_to_law | 再発率の時系列追跡 |
| DSC-003 | signal | `failed_ratio` 高止まりかつ `skipped=0` は実失敗優位の兆候 | 中 | 中 | ノイズではなく実故障を先行検知できる | monitor | `logs/factory_tests/integration_test_20251215_234341.json`, `docs/p0_batches/P0_IMPLEMENTATION_TICKETS_2026-03-15.md` | 同条件で業務影響が軽微かつ誤検知率が閾値超過なら兆候として弱い | 監視候補 | promoted_to_law | 誤検知率の継続計測 |
| DSC-004 | cause | ceiling分析対象で `top1/raw_score` が全0（有効探索に乗っていない） | 高 | 中 | 生成以前に評価経路不活性を疑える | evaluator/selection | `no_stall/research/exp/selection_ceiling_analysis_v01.json` | `raw_score` 以外の選抜スコアで有効探索が確認されるなら限定的発見に下げる | 実験設計候補, 特徴量見直し候補 | promoted_to_experiment | selection経路イベントの再計測 |
| DSC-005 | meaning | 複数 ladder smoke で `avg_feature_variance_lineage_diversity=0.0` | 中 | 中 | lineage_diversity が当該条件で説明力弱い可能性 | feature設計/探索戦略 | `no_stall/research/exp/ladder_smoke_9_20260309_193651/adaptive_civilization_summary_v01.json` | lineage_diversity 以外の条件では説明力が出るなら限定的発見に下げる | 特徴量見直し候補, 実験設計候補 | promoted_to_experiment | 代替特徴量との比較検証 |

## 2. 次回検証キュー
| 発見ID | 次回検証 | 判定基準 | 期限 | 状態 |
|---|---|---|---|---|
| DSC-001 | `success_rate>=0.9 and total_operations=0` の日次件数推移を記録 | 1週間で連続発生有無を判定 | 2026-03-22 | todo |
| DSC-002 | retry全救済イベント後の再発率を確認 | 同一タスクで7日以内再発率を算出 | 2026-03-22 | todo |
| DSC-003 | failed_ratio 条件の誤検知率を確認 | 誤検知 <= 20% を目標 | 2026-03-22 | todo |
| DSC-004 | selection source events の有効値比率を算出 | `raw_score>0` イベント比率が上がるか | 2026-03-29 | todo |
| DSC-005 | lineage 以外特徴量で説明力比較 | 代替特徴量の分散/相関が有意か | 2026-03-29 | todo |

## 3. 昇格判定ルール（軽量）
- 法則候補: 2回以上再現し、観測指標と閾値が明確なもの。
- 監視候補: 誤検知コストが低く、継続観測価値が高いもの。
- 特徴量見直し候補: 説明力不足、または常時ゼロ/不活性が確認されたもの。
- 実験設計候補: 因果が未確定だが運用影響が大きいもの。
- manual insight: 意思決定には有用だが、現時点で定式化しにくいもの。

## 4. 昇格状態定義
- `open`: 初期登録。昇格先は未確定。
- `promoted_to_law`: LAWへ昇格し、運用ルールに反映済み。
- `promoted_to_monitor`: 監視専用ルールへ昇格済み。
- `promoted_to_experiment`: 実験設計キューへ昇格済み。
- `closed`: 検証完了または価値が限定的と判断してクローズ。
