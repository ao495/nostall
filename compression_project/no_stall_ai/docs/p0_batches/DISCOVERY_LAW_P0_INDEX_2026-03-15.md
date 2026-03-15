# DISCOVERY_LAW_P0_INDEX_2026-03-15

## 0. 目的
- 目的: `DISCOVERY`・`LAW`・`P0実装` の対応関係を1枚で追跡する。
- バッチID: `P0-batch-2026-03-15`
- 更新日: `2026-03-15`

## 1. 横断対応表
| Discovery ID | Discovery概要 | 昇格先 | 昇格状態 | 対応Law | 対応Ticket/実装 | 現在の主運用先 |
|---|---|---|---|---|---|---|
| DSC-001 | 高成功率でも `total_operations=0` が起きる（空成功） | 監視候補, 法則候補 | promoted_to_law | `LAW-001` | `TICKET-002` (`scripts/run_law001_dashboard_v01.py`) | dashboard |
| DSC-002 | retry 全救済後も失敗負債は残る | 監視候補, 法則候補 | promoted_to_law | `LAW-003` | `TICKET-003` (`scripts/run_law003_alert_v01.py`) | alert + dashboard |
| DSC-003 | `failed_ratio` 高止まり + `skipped=0` は実失敗優位兆候 | 監視候補 | promoted_to_law | `LAW-002` | `TICKET-001` (`scripts/run_law002_monitor_v01.py`) | monitor |
| DSC-004 | ceiling分析で `top1/raw_score=0`（評価経路不活性の疑い） | 実験設計候補, 特徴量見直し候補 | promoted_to_experiment | - | - | experiment queue |
| DSC-005 | `lineage_diversity` 分散0で説明力が弱い可能性 | 特徴量見直し候補, 実験設計候補 | promoted_to_experiment | - | - | feature redesign queue |

## 2. 未接続ギャップ
| Discovery ID | ギャップ内容 | 次アクション | 期限 |
|---|---|---|---|
| DSC-004 | LAW未接続、実験条件の定量化不足 | selection経路イベントで `raw_score>0` 比率を継続計測 | 2026-03-29 |
| DSC-005 | LAW未接続、代替特徴量評価未完了 | lineage以外特徴量の分散・相関を比較し候補更新 | 2026-03-29 |

## 3. 状態運用ルール
- `open`: Discovery登録済み、昇格先未確定。
- `promoted_to_law`: LAW ID と運用先（monitor/dashboard/alert）が紐付いた状態。
- `promoted_to_monitor`: 監視運用にのみ昇格し、LAW化は保留の状態。
- `promoted_to_experiment`: 実験設計または特徴量見直しキューへ移送済み状態。
- `closed`: 反証または価値収束により終了。
