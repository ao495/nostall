# DIFF_TRIAGE_2026-03-15

## 0. 方針
- 目的: 残差分を `保留 / 破棄 / 後回し` に機械分類し、次アクションを固定する。
- 対象: `git status --short` 時点の未コミット差分。
- 注意: この文書は「分類のみ」。削除・退避は未実行。

## 1. サマリ（上位ディレクトリ）
- `no_stall`: 490
- `tests`: 179
- `scripts`: 113
- `temp`: 55
- `docs`: 44
- `analysis`: 25
- その他: 7

## 2. 機械分類ルール
- 保留:
  - 近いうちに触る可能性が高い未完成コード。
  - 削除すると痛いが、今は主線に混ぜないもの。
- 破棄:
  - 再生成可能な一時生成物、実行ログ、ローカル一時ファイル。
- 後回し:
  - 価値はあるが P0 主線とは別テーマでまとめるべきもの。

## 3. 分類結果（パターン単位）

### 主線対象外（このrepoの整理対象外）
- `../../VirtualDesktop` — 別ワークツリー差分。NoStall主線の管理対象外。
- `../nostall-clean-tmp` — 一時検証用ワークツリー。主線対象外。
- `../../excel_analyzer` — 別プロジェクト。主線対象外。
- `../../no-stall` — 別プロジェクト。主線対象外。
- `../../wordsercher` — 別プロジェクト。主線対象外。
- `nostall-cursor` — 別ワークツリー扱い。主線対象外。
- 方針: 「削除」ではなく「見ない」を決める。NoStall主線の差分判断から除外する。

### 保留
- `no_stall/sandbox/*.py`（実行環境系の変更）
- `no_stall/scheduler/*.py`（スケジューラ実装変更）
- `no_stall/zero_inference/*.py`（推論実装変更の一部）
- `tests/test_execution_sandbox_v01.py`
- `tests/test_parallel_decision_pipeline_v061.py`
- `tests/test_runtime_search_events_v01.py`（`sandbox.runtime.search.events` の共通正規化テスト。現時点では D1/D2/D3 への所属を確定しないため保留）

### 破棄
- `temp/**`（すべて一時生成物）
- `artifacts/p0_batch_last.json`
- `artifacts/p0_batch_last.md`
- `artifacts/p0_batch_history.jsonl`
- `artifacts/law001_dashboard_last.json`
- `artifacts/law001_dashboard_last.md`
- `artifacts/law002_monitor_last.json`
- `artifacts/law003_alert_last.json`
- `artifacts/law_monitor_events.jsonl`
- `artifacts/law_alert_events.jsonl`
- `../../VirtualDesktop`（外部ワークツリー差分）
- `../nostall-clean-tmp`（外部ワークツリー差分）
- `../../excel_analyzer`（外部ワークツリー差分）
- `../../no-stall`（外部ワークツリー差分）
- `../../wordsercher`（外部ワークツリー差分）

### 後回し
- `ui-failure-analysis`
  - `analysis/ui_failure_*`
  - `analysis/driver/**`
  - `tests/test_ui_failure_*`
  - 次の独立コミット候補: `next: ui-failure-analysis`
- `research-loop-expansion`
  - `no_stall/research/**` の大量差分
  - `docs/*.md` のうち研究設計系（`UI_*`, `V20_*`, `V21_*`, `adapter_*` など）
  - `scripts/*research*`, `scripts/*selection*`, `scripts/*physics*` 系の追加群
  - `tests/test_build_*`, `tests/test_run_*` の研究拡張群
  - 次の独立コミット候補: `next: research-loop-expansion`
- `runtime-scheduler-refactor`
  - `no_stall/scheduler/**` の変更群
  - `no_stall/sandbox/**` の変更群
  - `no_stall/zero_inference/**` の変更群
  - `scripts/*scheduler*`, `scripts/*runtime*`, `scripts/*ui_plan*` 系の追加群
  - `tests/test_scheduler_*`, `tests/test_runtime_*` の拡張群
  - 次の独立コミット候補: `next: runtime-scheduler-refactor`
- その他後回し
  - `goals` 配下差分
  - `scripts` / `tests` のテーマ未確定分

## 4. 次アクション（推奨順）
1. 破棄候補のうち `temp/**` と `artifacts/law*`, `artifacts/p0_batch_*` を先に削除。
2. 外部ワークツリー差分（`../..` など）はこの repo の整理対象外として除外管理。
3. 後回しをテーマ別に分割:
   - `next: ui-failure-analysis`
   - `next: research-loop-expansion`
   - `next: runtime-scheduler-refactor`
4. 保留は現状維持し、次着手時に小さな救出コミットへ昇格。

## 5. 実施ログ
- [x] `artifacts/law*` と `artifacts/p0_batch_*` を削除（再生成可能分のみ）
- [x] `temp/**` を削除
- [x] 外部ワークツリー差分を `主線対象外` として定義
- [x] 後回しを3テーマへ束ね
- [x] 次着手テーマを `runtime-scheduler-refactor` に固定

## 6. Active Next
- active: `runtime-scheduler-refactor`
- 実行計画: `docs/NEXT_RUNTIME_SCHEDULER_REFACTOR_2026-03-15.md`

## 7. Progress Log (ui-failure-analysis)
- `1d7bb64` `feat: add ui failure compare and classifier v01 baseline`
  - 追加: `ui_failure_compare_v01` / `ui_failure_feature_extractor_v01` / `ui_failure_classifier_v01`
  - テスト: `python -m pytest -q tests/test_ui_failure_compare_v01.py tests/test_ui_failure_classifier_v01.py` (`8 passed`)
- `b0c8b0e` `feat: add ui failure law mapping and report baseline`
  - 追加: `ui_failure_law_mapper_v01` / `ui_failure_law_report_v01` / `ui_failure_laws_v01.json`
  - テスト: `python -m pytest -q tests/test_ui_failure_law_mapper_v01.py tests/test_ui_failure_law_report_v01.py` (`2 passed`)
- 残タスク方針:
  - `ui-failure-analysis` は引き続き「1文で説明できる束」単位で小コミット化する。
  - 束が大きくなる場合は `research-loop-expansion` 着手前にここへ分類理由を追記する。

## 8. Progress Log (research-loop-expansion)
- `80df587` `feat: add research memory engine baseline for top chain rows`
  - 追加: `no_stall/research/memory_engine_v01.py` / `tests/test_memory_engine_v01.py`
  - 束の説明: 「top chains payload を memory row へ正規化し、保存用スキーマへ載せる基盤」
  - テスト: `python -m pytest -q tests/test_memory_engine_v01.py` (`2 passed`)
- `eacc32c` `feat: add top research chain builder from research map`
  - 追加: `no_stall/research/build_top_research_chains_v01.py` / `tests/test_build_top_research_chains_v01.py`
  - 束の説明: 「research_map.jsonl の task/law イベントから top chains を抽出して JSON/MD を生成する基盤」
  - テスト: `python -m pytest -q tests/test_build_top_research_chains_v01.py` (`1 passed`)
- `5c15d75` `feat: add memory ingest runner for top chain rows`
  - 追加: `no_stall/research/run_memory_ingest_v01.py` / `tests/test_run_memory_ingest_v01.py`
  - 束の説明: 「top chains 由来の memory rows を DuckDB へ ingest する最小実行導線」
  - テスト: `python -m pytest -q tests/test_run_memory_ingest_v01.py` (`1 passed`)
- `c99e721` `feat: add top chains summary dashboard with action payloads`
  - 追加: `no_stall/research/ui_action_payload_v01.py` / `no_stall/research/build_top_research_chains_dashboard_v01.py`
  - 追加: `tests/test_ui_action_payload_v01.py` / `tests/test_build_top_research_chains_dashboard_v01.py`
  - 束の説明: 「ingest 済み top chains/memory を参照して要約表示し、次アクション payload を生成する最小導線」
  - テスト: `python -m pytest -q tests/test_ui_action_payload_v01.py tests/test_build_top_research_chains_dashboard_v01.py` (`6 passed`)
- `d14866d` `feat: add research queue baseline and approved backlog bridge`
  - 追加: `no_stall/research/research_queue_v01.py` / `no_stall/research/approved_backlog_to_research_queue_v01.py`
  - 追加: `tests/test_research_queue_v01.py` / `tests/test_approved_backlog_to_research_queue_v01.py`
  - 束の説明: 「summary/action で決めた候補を research queue へ投入し、approved backlog を queue 実行導線へ接続する最小基盤」
  - テスト: `python -m pytest -q tests/test_research_queue_v01.py tests/test_approved_backlog_to_research_queue_v01.py` (`10 passed`)
- `7569606` `feat: add law validation runner baseline`
  - 追加: `no_stall/research/law_validation_runner_v01.py` / `tests/test_law_validation_runner_v01.py`
  - 束の説明: 「research queue 由来の law candidate を validation 実行へ接続し、validation result を JSONL へ返す最小導線」
  - テスト: `python -m pytest -q tests/test_law_validation_runner_v01.py` (`2 passed`)
- `c4f0fb0` `feat: add research loop summary export baseline`
  - 追加: `no_stall/research/build_research_loop_summary_v01.py` / `tests/test_build_research_loop_summary_v01.py`
  - 束の説明: 「validation/queue を含む research loop 指標を JSON/MD へ要約出力する review/export 最小導線」
  - テスト: `python -m pytest -q tests/test_build_research_loop_summary_v01.py` (`1 passed`)
- 残タスク方針:
  - 次束も `research-loop-expansion` 内で「1文で説明できる最小機能」単位を維持する。

## 9. Checkpoint (research-loop-expansion)
- 現在の骨格:
  - `build` : `eacc32c` top research chain builder
  - `normalize` : `80df587` memory engine baseline
  - `ingest` : `5c15d75` memory ingest runner
  - `summarize/read` : `c99e721` top chains summary dashboard + action payload
  - `queue bridge` : `d14866d` research queue + approved backlog bridge
  - `validate` : `7569606` law validation runner baseline
- 現時点の到達:
  - 研究ループの下地は「生成→保存→参照→queue投入→validation実行」まで一連で到達。
- 未接続ポイント:
  - validation 結果の review/export 導線の明示
  - summary と validation の統合出力（再利用しやすい JSON/MD）の定義
- 次の分岐候補:
  - A) 出力強化（review/export）
  - B) summary/validation の統合要約強化
  - C) 別テーマへ移行（`ui-failure-analysis` 続き or 他）

## 10. Milestone Fixed (research-loop-expansion)
- 固定日: `2026-03-15`
- 固定範囲:
  - `build -> normalize -> ingest -> summarize/read -> queue bridge -> validate -> review/export`
- 固定理由:
  - 最小束 + テスト + triage 記録の3点で導線が一周し、研究ループの実運用下地として十分成立。
- 次着手の優先順（別途小束で実施）:
  - 1) `review/export` の受け手強化（review ドキュメント整形や比較表示）
  - 2) `summary/validation` の統合出力
  - 3) 別テーマ（`ui-failure-analysis` / `runtime-scheduler-refactor` 残件）
