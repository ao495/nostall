# LOG_LAW_EXTRACTION_2026-03-15

## 0. 目的
- 目的: `P0-batch-2026-03-15` の初回バッチ用に4区分ログを浅く抽出する。
- 対象期間: `2025-12-14` から `2026-02-24`
- 対象システム: `factory_tests / recovery`
- 担当: ``
- 更新日: `2026-03-15`

## 1. 対象ログセット（4区分）
| 区分 | ログID/パス | 期間 | 選定理由 |
|---|---|---|---|
| 代表成功 | `logs/factory_tests/integration_test_20251214_015510.json` | 2025-12-14 | 成功率100%の代表ケース |
| 代表停滞 | `logs/factory_tests/integration_test_20251215_234341.json` | 2025-12-15 | 成功率50%、未実装エラーが連続 |
| 突破直前/直後 | `artifacts/after_merge_heal.json` | 2026-02-24 | 初期失敗4件をリトライで全回復 |
| 最近安定運用 | `logs/factory_tests/loop_heal_2025-12-17_04-53-32.json` | 2025-12-17 | 初回/最終とも 6/6 passed |

## 2. 事実メモ（観測値）
| ログID | 指標 | 値 | 変化点 | 備考 |
|---|---|---|---|---|
| integration_test_20251214_015510 | success_rate | 100.0 | 高止まり | ただし `total_operations=0` |
| integration_test_20251214_015510 | failed_ratio | 0/6 | 低 | `skipped=0` |
| integration_test_20251215_234341 | success_rate | 50.0 | 低下 | 前日100%から悪化 |
| integration_test_20251215_234341 | failed_ratio | 3/6 | 上昇 | 失敗理由は `not implemented in minimal mode` |
| after_merge_heal | failed_total | 4 | 初期失敗あり | リトライ対象4件 |
| after_merge_heal | retry_success_rate | 4/4 | 回復 | `retry_failed=0` |
| loop_heal_2025-12-17_04-53-32 | initial/final success | 6/6 -> 6/6 | 安定 | `iterations=1`, `pdca_results=[]` |

## 3. 法則抽出

### 3.1 観測法則（What）
| ID | 条件（If） | 観測（Then） | 観測指標 | 信頼度(高/中/低) | 適用範囲 | 根拠ログ |
|---|---|---|---|---|---|---|
| OBS-001 | `success_rate=100%` かつ `total_operations=0` | 見かけ上グリーンでも実処理健全性は未確認 | `success_rate`, `total_operations` | 高 | integration test全般 | integration_test_20251214_015510 |
| OBS-002 | `failed_ratio>=0.5` かつ `skipped=0` | 実失敗が前面化している | `failed`, `total_tests`, `skipped` | 高 | integration test全般 | integration_test_20251215_234341 |
| OBS-003 | `failed_total>0` かつ `retry_success=failed_total` | 一時失敗は回復するが失敗負債は残る | `failed_total`, `retry_success`, `retry_failed` | 中 | recovery系 | after_merge_heal |

### 3.2 判断法則（Where to look next）
| ID | トリガー | 観測指標 | 優先確認ポイント | 非推奨の初動 | 信頼度(高/中/低) | 適用範囲 | 根拠ログ |
|---|---|---|---|---|---|---|---|
| JDG-001 | グリーン判定だが処理実績がゼロ | `total_operations=0` | 実処理系APIと操作履歴の有無を確認 | 成功率のみで健全判定する | 高 | dashboard/integration | integration_test_20251214_015510 |
| JDG-002 | 失敗が未実装エラーに集中 | `message=*not implemented*` | 実装モード差分（minimal/full）を先に確認 | 闇雲に再試行を増やす | 高 | integration/release gate | integration_test_20251215_234341 |
| JDG-003 | リトライで全回復 | `retry_success_rate=1.0` | 再発防止の恒久修正が未着手か確認 | 回復したのでクローズ扱いにする | 中 | recovery運用 | after_merge_heal |

### 3.3 介入法則（What to change）
| ID | 条件 | 観測指標 | 介入内容 | 期待効果 | 副作用/リスク | 信頼度(高/中/低) | 適用範囲 | 根拠ログ |
|---|---|---|---|---|---|---|---|---|
| ACT-001 | `success_rate` は高いが `total_operations=0` | success_rate, total_operations | ダッシュボードに「ゼロオペ緑化」警告を追加 | 偽陽性グリーンを可視化 | 一時的に警告が増える | 高 | dashboard | integration_test_20251214_015510 |
| ACT-002 | 未実装エラーが2件以上 | failed messages | アラート発火 + 実装タスク自動起票（提案のみ） | 停滞原因を早期固定 | 誤分類時の過剰通知 | 中 | integration/release gate | integration_test_20251215_234341 |
| ACT-003 | リトライ全成功 | failed_total, retry_success | 「回復済みだが負債あり」フラグを監視へ送る | 再発防止を後追いしやすい | フラグ過多の可能性 | 中 | recovery | after_merge_heal |
