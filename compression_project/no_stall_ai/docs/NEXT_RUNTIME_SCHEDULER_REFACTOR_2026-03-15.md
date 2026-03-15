# NEXT_RUNTIME_SCHEDULER_REFACTOR_2026-03-15

## 0. 目的
- 目的: `runtime-scheduler-refactor` を独立テーマとして切り出し、最初の1コミットに落とす。
- 状態: `active_next_theme`
- 根拠: `DIFF_TRIAGE_2026-03-15.md` の優先順（太くする -> 見える化 -> 広げる）。

## 1. スコープ（機械抽出）
- 抽出条件:
  - `no_stall/scheduler/**`
  - `no_stall/sandbox/**`
  - `no_stall/zero_inference/**`
  - `scripts/*(scheduler|runtime|ui_plan)*`
  - `tests/test_scheduler_*`, `tests/test_runtime_*`, `tests/test_run_runtime_*`
- 抽出件数: `59`

## 2. 最初の成功条件（小）
- 差分対象を1束に限定できる。
- 残すもの / 後回しを明示できる。
- 独立コミット1本（small slice）に落とせる。

## 3. small slice 提案（Commit A）
### A-1. 先に残す（このコミットで扱う）
- `scripts/run_runtime_execution_phase_v01.py`
- `scripts/run_scheduler_execution_pipeline_v01.ps1`
- `scripts/register_scheduler_execution_pipeline_task_v01.ps1`
- `tests/test_run_runtime_execution_phase_v01.py`
- `tests/test_scheduler_execution_manifest_writer_v01.py`
- `tests/test_scheduler_execution_result_writer_v01.py`

### A-2. このコミットで触らない（次段）
- `no_stall/zero_inference/**` 一式（広がりが大きいため次段へ）
- `scripts/run_ui_plan_*` 一式（UI計画テーマとして分離）
- `tests/test_scheduler_queue_*` 大量群（Queueテーマに分割）

## 4. 次の分割候補
- Commit B: `scheduler-queue-refactor`（queue consumer/writer/executor と対応テスト）
- Commit C: `zero-inference-runtime-bridge`（zero_inference と runtime 接続）
- Commit D: `ui-plan-runner-path`（`run_ui_plan_*` と関連テスト）

## 5. 実行メモ
- まず `git add` は A-1 のみを明示指定する。
- コミット前に `python -m pytest -q` で A-1 に関係するテストのみ実行する。
- A-1 コミット後に残差分を再集計し、B/C/D の順序を再判定する。
