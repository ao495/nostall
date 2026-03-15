# P0_IMPLEMENTATION_TICKETS_2026-03-15

## 0. メタ情報
- バッチID: `P0-batch-2026-03-15`
- 作成日: `2026-03-15`
- 対象Law: `LAW-001`, `LAW-002`, `LAW-003`
- レビュー日: `2026-03-22`

## TICKET-001: LAW-002 (monitor)
- ステータス: `implemented_v0 (2026-03-15)`
- Law ID: `LAW-002`
- 目的: 失敗率高止まりの早期検知
- 入力指標: `failed`, `total_tests`, `skipped`
- 判定条件: `failed / total_tests >= 0.3 and skipped == 0`
- 出力先: `monitor`（監視イベント）
- 表示文言: `High failure ratio detected (no skipped tests).`
- 受け入れ条件:
  - 条件一致時に監視イベントが1件記録される。
  - 条件不一致時は監視イベントが発火しない。
  - `total_tests == 0` の場合は判定スキップされる。
- 誤検知時の扱い: 通知はせずログ記録のみ。レビュー時に閾値を再調整する。
- 実装:
  - `scripts/run_law002_monitor_v01.py`
  - `tests/test_run_law002_monitor_v01.py`
  - 出力メタ: `law_id`, `batch_id`, `ticket_id`, `evaluated_at`
- テスト結果: `python -m pytest -q tests/test_run_law002_monitor_v01.py` -> `1 passed`

## TICKET-002: LAW-001 (dashboard)
- ステータス: `implemented_v0 (2026-03-15)`
- Law ID: `LAW-001`
- 目的: 空成功（ゼロオペ緑化）の可視化
- 入力指標: `success_rate`, `total_operations`
- 判定条件: `success_rate >= 0.9 and total_operations == 0`
- 出力先: `dashboard`（状態バッジ + カード）
- 表示文言: `Green without operations detected.`
- 受け入れ条件:
  - 条件一致時にダッシュボードで識別可能な警告バッジが表示される。
  - 条件不一致時は通常表示のままになる。
  - 日次集計で該当件数を確認できる。
- 誤検知時の扱い: 表示は維持し、アラートには昇格しない。次回レビューで条件式を見直す。
- 実装:
  - `scripts/run_law001_dashboard_v01.py`
  - `tests/test_run_law001_dashboard_v01.py`
- テスト結果: `python -m pytest -q tests/test_run_law001_dashboard_v01.py` -> `1 passed`

## TICKET-003: LAW-003 (alert)
- ステータス: `implemented_v0 (2026-03-15)`
- Law ID: `LAW-003`
- 目的: 再試行依存の構造兆候通知
- 入力指標: `failed_total`, `retry_success`, `retry_failed`
- 判定条件: `failed_total > 0 and retry_success == failed_total and retry_failed == 0`
- 出力先: `alert`（通知イベント）+ `dashboard`（負債フラグ）
- 表示文言: `Recovered by retry, debt remains.`
- 受け入れ条件:
  - 条件一致時に通知イベントが発火する。
  - 同時にダッシュボードへ負債フラグが表示される。
  - `retry_failed > 0` の場合は本チケット条件で通知しない。
- 誤検知時の扱い: 初回は低優先度通知として扱い、運用停止は行わない。
- 実装:
  - `scripts/run_law003_alert_v01.py`
  - `tests/test_run_law003_alert_v01.py`
  - 追記条件: `matched=True` のときのみ `law_alert_events.jsonl` に追記
- テスト結果: `python -m pytest -q tests/test_run_law003_alert_v01.py` -> `1 passed`

## TICKET-004: P0 batch runner (orchestration)
- ステータス: `implemented_v0 (2026-03-15)`
- 目的: `LAW-001/002/003` を1コマンドで実行し、レビュー用サマリーを生成する
- 実装:
  - `scripts/run_p0_law_batch_v01.py`
  - `tests/test_run_p0_law_batch_v01.py`
- 出力:
  - `artifacts/p0_batch_last.json`
  - `artifacts/p0_batch_last.md`
- 受け入れ条件:
  - 3 law の結果を集約できる
  - `matched_laws` と `message` をサマリーに含む
  - `batch_id` が全出力に反映される
- テスト結果: `python -m pytest -q tests/test_run_p0_law_batch_v01.py` -> `1 passed`
