# NoStall

Automatically repairs broken developer CLI environments and shows every decision it made.

```text
ModuleNotFoundError: No module named 'pytest'
  -> direct install failed
  -> fallback restored pip
  -> pytest works again
```

## What It Does

Your dev environment breaks. NoStall turns the failure into an auditable repair loop:

1. Detect the error type.
2. Build environment context.
3. Select a repair strategy.
4. Execute and verify it.
5. If it fails, fall back to the next strategy.
6. Write a Markdown decision log.

## Demo

```powershell
python -m no_stall.nl_cli.repair_cli_v01 repair missing_pytest `
  --error-output "ModuleNotFoundError: No module named 'pytest'"
```

Example output:

```text
Analyzing error...
  -> ModuleNotFoundError: No module named 'pytest'

Building context...
  venv_exists: yes
  venv_broken_likely: no
  requirements_exists: yes

Strategy selection...
  Selected: direct_install_strategy (priority 1)

Execution...
  Attempt 1/3: direct_install_strategy
    direct_pytest_install failed: No module named pip
    Score: 0.0 | Confidence: 0.0
    Fallback triggered

  Attempt 2/3: requirements_install_strategy
    upgrade_pip failed: No module named pip
    Score: 0.0 | Confidence: 0.0
    Fallback triggered

  Attempt 3/3: env_rebuild_strategy
    ensure_pip passed
    install_requirements passed
    Score: 1.0 | Confidence: 1.0

Recovery successful via fallback.
Full log: .nostall/logs/repair_missing_pytest_YYYYMMDD_HHMMSS.md
```

## Why This Matters

Most tools:

```text
Error -> Try one fix -> Failed -> You debug manually
```

NoStall:

```text
Error -> Try strategy A -> Verify -> Fallback to strategy B -> Fixed
```

The difference is not just automation. It is visible decision making.

## Quick Start

```powershell
python -m no_stall.nl_cli.repair_cli_v01 repair missing_pytest `
  --error-output "ModuleNotFoundError: No module named 'pytest'"
```

Machine-readable output:

```powershell
python -m no_stall.nl_cli.repair_cli_v01 repair missing_pytest --json
```

Dry run:

```powershell
python -m no_stall.nl_cli.repair_cli_v01 repair missing_pytest --dry-run
```

## Examples

- [Missing pytest with fallback](examples/missing_pytest_fallback.md)
- [Broken venv recovery](examples/broken_venv_recovery.md)
- [Path error resolution](examples/path_error.md)

## How It Works

- [How NoStall works](docs/how_it_works.md)
- [Decision log format](docs/decision_log.md)

## Current Scope

Implemented repair visibility:

- `missing_pytest`
- `path_error`
- decision logging
- Markdown reports
- human-readable CLI output
- JSON output for automation

Registered but still early-stage clusters:

- `permission_denied`
- `syntax_error`
- `assertion_error`

---

## Advanced Runtime Notes

# NoStall AI — Stopless Thinking Framework

> 🌐 **NoStall文明の入口はこちら → [Civilization Entry](#civilization-entry-nostall文明の入口)**


*Teach your AI to notice stalls, repair itself, and keep moving.*

NoStall AI is a runtime for agents that need to observe their own outputs, detect repetition or score drops, and automatically route themselves back on track. It ships with a PDCA loop, encrypted logging tied to license fingerprints, and a FastAPI service that keeps the cryptography in sync across every component.

---

## Overview

NoStall AI combines response-quality scoring, loop detection, and self-correction routes so agent runs can recover without manual intervention. The runtime is built around auditable events, deterministic replay for critical state transitions, and license-linked encryption for operational safety.

## Contract v1 quick path

NoStall is a safety control layer for LLM execution.

```powershell
nostall run "要件を整理して実装方針を提案して"
```

- Contract definition: [docs/positioning.md](docs/positioning.md)
- Contract schemas: [spec/nostall_contract_v1/](spec/nostall_contract_v1/)
- Contract examples: [examples/nostall_contract_v1/](examples/nostall_contract_v1/)
- Contract versioning policy: [docs/contract_versioning_policy.md](docs/contract_versioning_policy.md)
- Baseline status: `nostall_contract_v1` is baseline-fixed. Breaking changes require a new `v2` contract.

---

## The short story

> "PDCAをAI自身に学ばせる"—that line in the README convinced the operations team to give NoStall a try. Once installed, the logs started filling with events like pdca_start, parameter_adjustment, and key_rotated. Licenses were renewed, fingerprints changed, and the encryption keys rotated themselves without human intervention.
>
> The full narrative (Japanese) is available in [story.md](story.md), but the takeaway is simple: teach the AI how to check itself, and then protect that audit trail with rotating keys.

---

## Key capabilities

- **Self-healing PDCA** – the router scores each response, detects loops, and injects corrective prompts or self-explanations automatically.
- **Fingerprint-driven encryption** – StateLogger derives a Fernet key from the current license fingerprint; renewals rotate the key, revocations drop into safe mode.
- **License API** – /license/verify_license, /license/renew, /license/revoke expose health, fingerprints, and rotation hooks for downstream services.
- **PDCA + licensing** – the PDCA controller watches license expiry and rotates the log key if fewer than seven days remain.
- **Scheduled automation** – AutoPDCA runs continuous cycles, pauses when improvements stall, and resumes on schedule.
- **Policy promotion pipeline** – `scripts/run_policy_promotion_pipeline_v01.py` promotes repeatable interventions into candidate/promoted registry entries and writes `reports/policy/policy_promotion_report_v01.md`.

Design notes live in [docs/LICENSE_ENCRYPTION.md](docs/LICENSE_ENCRYPTION.md).
State-control policy summary lives in [docs/STATE_CONTROL_V1_DECISION.md](docs/STATE_CONTROL_V1_DECISION.md).

## State Control v1 Soak Operations

Use `scripts/run_state_control_soak_v01.py` for fixed-policy stability checks.

### Recommended commands

```powershell
# 5 cycles: smoke check
python scripts/run_state_control_soak_v01.py --cycles 5

# 40 cycles: short stability check
python scripts/run_state_control_soak_v01.py --cycles 40

# 80 cycles: medium stability check
python scripts/run_state_control_soak_v01.py --cycles 80
```

Default output:

```text
reports/loop/state_control_soak_report_v01.json
```

### Long-run monitoring (24–72h equivalent)

Track these fields in the soak report:

- `success_rate`
- `failure_streak_p95`
- `bucket_ratio` and `bucket_count` (`low/mid/high`)
- `low_reactivation_stall_count`
- `high_reentry_alert_count`

Operational expectation for State Control v1:

- `high` remains `0` (or near-zero)
- `low <-> mid` circulation persists
- `success_rate` stays stable

## License Endpoints

- `POST /license/verify_license`
- `POST /license/renew`
- `POST /license/revoke`

These endpoints are also listed in the OpenAPI docs at `/docs` and are designed to trigger key-rotation-safe updates in the runtime.

---

## Quick start

### 1. Install

`
python -m venv .venv
.venv\Scripts\activate         # Windows
pip install -r requirements.txt
`

### 2. CLI trial run

`
python -m no_stall_ai --prompt "demo" --json
`

- Encrypted logs land in 
ostall_log.enc.
- Without a license file (license.json) the system falls back to safe mode.

### 2.1 Natural language CLI v0

Install the editable package or script entrypoints first, then run:

```powershell
nostall-nl "LEADとnostallの誤差分析をしたい"
```

Integrated launcher entry:

```powershell
nostall ask "LEADとnostallの違いを知りたい"
```

Examples:

```powershell
nostall-nl "local LLMの比較を調査したい"
nostall-nl "LEADとnostallの誤差分析を分析したい" --json
nostall-nl "これをいい感じにして"
```

Current scope:

- `research` 系の依頼を `research_os_phase1_v01` へ接続
- `debug` 系の依頼を `debug_pytest_bridge_v01` へ接続（pytest 実行 + 要約）
- `improve` は未接続
- 解釈できない依頼は `unsupported` として例文を返す

Entry points:

- `nostall-nl "..."` = standalone natural language entry
- `nostall ask "..."` = launcher-integrated entry
- `debug` 返却スキーマ: `docs/nl_cli/debug_bridge_result_v01.schema.json`
- GUI向け prompt 生成:
  `python scripts/build_gui_debug_prompt_v01.py --input-json reports/nl_cli/debug_result.json`

Debug 自動成果物（`nostall-nl` 実行時）:

- `--debug-artifacts-dir`（default: `artifacts/nl_cli/debug`）配下に `run_id` ディレクトリを作成
- `--debug-runs-index-path`（default: `logs/nl_cli/debug_runs_index.jsonl`）へ 1run 1record で追記
- `debug_result.json` を常に保存
- `--emit-gui-prompt`（default: on）のとき:
  - `gui_debug_prompt.md`
  - `gui_debug_prompt_manifest.json`
  - ただし `failure_kind=command_not_found` は自動抑止（`gui_prompt_reason=environment_failure_skipped`）
- 履歴集計: `python scripts/build_debug_runs_summary_v01.py --input-jsonl logs/nl_cli/debug_runs_index.jsonl`
  - 主指標: `success_rate`, `gui_prompt_emitted_rate`, `environment_failure_rate`
- GUI返答取り込み:
  `python scripts/import_gui_debug_response_v01.py --gui-response-md artifacts/nl_cli/debug/<run_id>/gui_response.md --debug-result-json artifacts/nl_cli/debug/<run_id>/debug_result.json --gui-prompt-manifest-json artifacts/nl_cli/debug/<run_id>/gui_debug_prompt_manifest.json --out-json artifacts/nl_cli/debug/<run_id>/fix_plan_v01.json`
- `nostall ask` / `nostall-nl` 統合オプション:
  - `--gui-response-md`
  - `--debug-result-json`
  - `--gui-prompt-manifest-json`
  - `--fix-plan-out-json`
  - `--fix-plan-runs-index-path`（default: `logs/nl_cli/fix_plan_runs_index.jsonl`）
- fix plan verify:
  `python scripts/run_fix_plan_verify_v01.py --fix-plan-json artifacts/nl_cli/debug/<run_id>/fix_plan_v01.json --out-json artifacts/nl_cli/debug/<run_id>/fix_plan_verify_result_v01.json`
- `nostall ask` / `nostall-nl` verify オプション:
  - `--verify-fix-plan-json`
  - `--verify-out-json`
  - `--fix-plan-verify-runs-index-path`（default: `logs/nl_cli/fix_plan_verify_runs_index.jsonl`）
  - `--verify-max-tail-chars`
  - `--verify-timeout-sec`
- 横断サマリ:
  `python scripts/build_gui_cli_loop_summary_v01.py --debug-index-jsonl logs/nl_cli/debug_runs_index.jsonl --fix-plan-index-jsonl logs/nl_cli/fix_plan_runs_index.jsonl --verify-index-jsonl logs/nl_cli/fix_plan_verify_runs_index.jsonl`
  - 主指標: `fix_plan_generated_rate`, `verify_executed_rate`, `verify_success_rate`
  - 内訳: `by_failure_kind`, `by_gui_prompt_reason`, `by_include_inference`, `warning_bucket_verify_success`
- 前回比較（delta report）:
  `python scripts/build_gui_cli_loop_delta_report_v01.py --current-summary-json reports/nl_cli/gui_cli_loop_summary_v01.json --previous-summary-json reports/nl_cli/previous/gui_cli_loop_summary_v01.json`
  - 比較観点: `verify_success_rate` 差分、`by_failure_kind` 差分、`by_include_inference` 差分、`warning_bucket_verify_success` 差分
- fix plan スキーマ: `docs/nl_cli/fix_plan_v01.schema.json`
- fix plan verify スキーマ: `docs/nl_cli/fix_plan_verify_result_v01.schema.json`
- fix plan verify ポリシー: `docs/nl_cli/fix_plan_verify_policy_v01.md`
- v1.1 baseline（environment failure 分流固定）: `docs/nl_cli/GUI_CLI_LOOP_V11_BASELINE.md`
- v1.2 assertion 実験メモ（A/B ハーネス）: `docs/nl_cli/GUI_CLI_LOOP_V12_ASSERTION_EXPERIMENT.md`
- v1.2 昇格ゲート（Go/Hold テンプレ）: `docs/nl_cli/GUI_CLI_LOOP_V12_PROMOTION_GATE.md`
- v1.2 昇格ゲート実行記録（2026-03-30）: `docs/nl_cli/GUI_CLI_LOOP_V12_PROMOTION_GATE_RUN_20260330.md`
- v1.2 assertion baseline（限定適用）: `docs/nl_cli/GUI_CLI_LOOP_V12_ASSERTION_BASELINE.md`
- v1.3 import 昇格ゲート（Go/Hold テンプレ）: `docs/nl_cli/GUI_CLI_LOOP_V13_IMPORT_PROMOTION_GATE.md`
- v1.3 import 昇格ゲート実行記録（2026-03-30）: `docs/nl_cli/GUI_CLI_LOOP_V13_PROMOTION_GATE_RUN_20260330.md`
- v1.3 import baseline candidate（限定適用）: `docs/nl_cli/GUI_CLI_LOOP_V13_IMPORT_BASELINE_CANDIDATE.md`

### 2.2 Natural language CLI evaluation loop

The natural language CLI is evaluated with a fixed-input experiment loop:

`fixed inputs`
-> `baseline unknown log`
-> `current unknown log`
-> `summary`
-> `compare`

Fixtures:

- compare: `tests/fixtures/nl_cli_compare_inputs_v01.txt`
- debug: `tests/fixtures/nl_cli_debug_inputs_v01.txt`

Run compare experiment:

```powershell
python scripts/run_nl_cli_compare_experiment_v01.py
```

Run debug experiment:

```powershell
python scripts/run_nl_cli_compare_experiment_v01.py --preset debug
```

Main outputs:

- compare baseline/current/compare: `reports/nl_cli/compare_experiment_v01/`
- debug baseline/current/compare: `reports/nl_cli/debug_experiment_v01/`

Important files:

- `baseline_unknown_summary_v01.json`
- `current_unknown_summary_v01.json`
- `unknown_compare_v01.json`

Status interpretation:

- `improved`: unsupported count decreased
- `unchanged`: no measurable change
- `regressed`: unsupported count increased

What to check beyond status:

- `total_unsupported`
- `candidate_delta`
- `new_unknown_patterns`
- `notes`

### 2.3 Prompt evolution v0 (NoStall controlled)

`prompt generation -> same-condition execution -> metric evaluation -> NoStall decision -> lineage log`

Run with example config:

```powershell
python scripts/run_prompt_evolution_v0.py --config configs/prompt_evolution_v0.example.json
```

Real-run mode (JSONL trial logs):

```powershell
python scripts/run_prompt_evolution_v0.py --config configs/prompt_evolution_v0.jsonl_mode.example.json --base-dir .
```

`trial_records_jsonl` format (one line per run):

```json
{"prompt_id":"p_001","task_id":"t001","success":true,"format_ok":true,"retry_count":1,"error":false}
```

Observation memo (for v0 review):

```powershell
python scripts/build_prompt_evolution_observation_v0.py --report-json reports/prompt_evolution_v0/prompt_evolution_report_v0.json
```

Main outputs:

- report: `reports/prompt_evolution_v0/prompt_evolution_report_v0.json`
- lineage registry: `logs/prompt_evolution_v0/prompt_registry_v0.jsonl`
- run metrics: `logs/prompt_evolution_v0/eval_runs_v0.jsonl`
- observation memo: `reports/prompt_evolution_v0/prompt_evolution_observation_memo_v0.json`

### 3. Launch the FastAPI server

`
python -m no_stall.server
`

Open http://localhost:8000 for the status endpoint, or http://localhost:8000/docs for the interactive OpenAPI UI. License routes are mounted under /license.

---

## NoStall Excel Support v01

The Excel support pipeline is now implemented for `extract`, `aggregate`, and `check` with the same safety contract.

### Common execution flow

`task payload`
-> `schema validation`
-> `semantic validation`
-> `guard`
-> `executor (category-specific)`
-> `diff summary`
-> `save`
-> `run log validation`
-> `result`

### Architecture split

- `base` (`run_task_with_io_base_v01`) = shared safety path (exec_id, backup, save, run_log validation)
- `executor` (`extract/aggregate/check`) = category-specific business logic
- `schema/guard/diff/run_log` = contracts and auditability

### Category responsibilities

- `extract`: `filter`, `select_columns`, `sort`
- `aggregate`: `groupby`, `aggregate`, `sort`
- `check`: `check_*` rules + reason-column append

### Unified failure contract

- `result.success = false`
- `result.output_path = null`
- human-readable error codes/messages in `errors`

### Safety principles

- overwrite forbidden by default
- backup before execution
- guard before execution
- run log validated after execution

### Minimal task examples

`extract`:

```json
{
  "exec_id": "NSTL-20260325-0001",
  "input": { "file_path": "C:/work/source.csv", "file_type": "csv", "sheet_name": null, "has_header": true },
  "preview": { "rows": 50 },
  "output": { "directory": "C:/work/out", "format": "csv", "file_name_mode": "auto" },
  "task": {
    "category": "extract",
    "operations": [
      { "type": "filter", "conditions": [{ "column": "status", "operator": "eq", "value": "done" }], "logical_op": "and" },
      { "type": "select_columns", "columns": ["id", "status", "amount"] },
      { "type": "sort", "keys": [{ "column": "amount", "order": "desc" }] }
    ]
  },
  "safety": { "backup_required": true, "overwrite_forbidden": true, "stop_on_ambiguity": true, "stop_on_error": true },
  "meta": { "request_text": "done only, amount desc", "created_at": "2026-03-25T10:15:30+09:00" }
}
```

`aggregate`:

```json
{
  "task": {
    "category": "aggregate",
    "operations": [
      { "type": "groupby", "keys": ["department"] },
      { "type": "aggregate", "metrics": [{ "column": "id", "func": "count", "as": "count_id" }, { "column": "amount", "func": "sum", "as": "sum_amount" }] },
      { "type": "sort", "keys": [{ "column": "sum_amount", "order": "desc" }] }
    ]
  }
}
```

`check`:

```json
{
  "task": {
    "category": "check",
    "operations": [
      { "type": "check_blank", "columns": ["name"] },
      { "type": "check_duplicate", "columns": ["id"] },
      { "type": "check_type", "rules": [{ "column": "amount", "expected": "number" }, { "column": "date", "expected": "date" }] },
      { "type": "append_reason_column", "column_name": "check_result" }
    ]
  }
}
```

### Test status (v01 core)

- `schema + semantic + diff + guard + extract + aggregate + check` path tests: `58 passed`

### Fixed business scenarios

- `examples/nostall_excel_v01/scenario_01_extract_done_to_csv.task.json`
- `examples/nostall_excel_v01/scenario_02_aggregate_department_counts.task.json`
- `examples/nostall_excel_v01/scenario_03_check_blank_duplicate_type.task.json`
- scenario integration test: `tests/test_excel_support_scenarios_v01.py`
- completion memo: `docs/nostall_excel/V01_COMPLETION.md`

### Minimal CLI

Run with task JSON only:

```bash
python -m no_stall.excel_support.cli_v01 --task examples/nostall_excel_v01/scenario_01_extract_done_to_csv.task.json
```

Run with explicit input/output override:

```bash
python -m no_stall.excel_support.cli_v01 --task examples/nostall_excel_v01/scenario_01_extract_done_to_csv.task.json --input data/tickets.csv --output-dir out
```

CLI summary output fields:

- `success`
- `exec_id`
- `output_path`
- `backup_path`
- `row_count_delta`
- `run_log_path`

Default run log save directory:

- `logs/nostall_excel_v01`

Exit codes:

- success: `0`
- guard stop / validation / execution failure: `1`

---

## Civilization Entry (NoStall文明の入口)

NoStallの文明進化ラインは、Scheduler/Reasoning/Parallelの循環で進みます。  
まずは1サイクル実行して、Dashboardで状態を観測してください。

### Start one civilization cycle

```powershell
pwsh ./no_stall/research/run_scheduler_pipeline.ps1
```

### Main outputs to check

- `no_stall/scheduler/scheduler_dashboard.html`
- `no_stall/dashboard/research_center.html`
- `no_stall/research/net_mini_outputs/parallel_outputs_log.json`
- `no_stall/research/net_mini_outputs/parallel_outputs_history_v05.jsonl`
- `no_stall/research/net_mini_outputs/parallel_integration_tree_v051.json`

### Semantic profile defaults (parallel decision)

- `standard` (default): `winner_only`
  - `winner_changed_from_prev_cycle=true`
  - `validated_count_delta_from_prev_cycle=false`
- `high_quality`: `winner_plus_validated`
  - `winner_changed_from_prev_cycle=true`
  - `validated_count_delta_from_prev_cycle=true`

CLI example:

```powershell
python -m no_stall.parallel_decision.run_parallel_decision_pipeline_v061 --semantic-profile standard
python -m no_stall.parallel_decision.run_parallel_decision_pipeline_v061 --semantic-profile high_quality
```

Environment overrides (higher priority than profile defaults):

- `NOSTALL_SEM_WINNER_CHANGED` (`1/0`, `true/false`, `on/off`)
- `NOSTALL_SEM_VALIDATED_DELTA` (`1/0`, `true/false`, `on/off`)

### Civilization roadmap

- `docs/ROADMAP_GEN0_GEN10.md`
- `docs/INDEX.md`
- PhaseGateMini の運用・レポート構造: `docs/PHASE_GATE_OPERATIONS_V01.md`
- Commander 503 の cycle 追跡: `reports/commander/commander_503_cycle_index_v01.md`
- 中断復帰チェックポイント: `docs/WORK_CHECKPOINT_TOOL_V01.md`
- 中断復帰 wrapper: `docs/WORK_CHECKPOINT_RUNNER_V01.md`
- 中断復帰 run index: `docs/WORK_CHECKPOINT_RUN_INDEX_V01.md`

---

## How fingerprint-based encryption works

1. Hash the license key with SHA-256 to obtain a **license fingerprint**.
2. Derive a Fernet key from the fingerprint and let StateLogger encrypt every JSONL entry.
3. /license/renew updates the key → fingerprints change → 
otate_key() writes a key_rotated audit event.
4. /license/revoke disables encryption so operators can inspect plaintext during safe mode.
5. PDCA checks license_manager.verify() during ct() and rotates early if fewer than seven days remain.

In short: the fingerprint is the cryptographic identity that keeps logs, APIs, and PDCA analytics in sync.

---

## Building a single-file executable

PyInstaller is configured via 
ostall-ai.spec to bundle the core modules plus license metadata:

`
pyinstaller nostall-ai.spec --noconfirm --clean
`

`python
# nostall-ai.spec (excerpt)
datas=[
    ('config.yaml', '.'),
    ('license.json', '.'),
    ('version.json', '.'),
    ('no_stall', 'no_stall'),
]
hiddenimports=['tools.no_stall_analyzer', 'no_stall.api.license_server']
`

> Note: include additional binaries (e.g., unicodedata.pyd) if your Python distribution keeps them separate. Code signing is not performed by default.

---

## Version

ersion.json

`json
{
  "name": "no_stall_ai",
  "version": "1.0.0-enterprise"
}
`

See [CHANGELOG.md](CHANGELOG.md) for release notes.

---

## License

MIT License. See [LICENSE](LICENSE).

---

## Further reading

- Architecture memo: [docs/LICENSE_ENCRYPTION.md](docs/LICENSE_ENCRYPTION.md)
- Narrative introduction (JP): [story.md](story.md)
- REST contract: [license.yaml](license.yaml)

---

## Research Findings (Local LLM Routing, 2026-03)

NoStall local-routing benchmarks were executed with A/B settings and concurrency stress tests.

- A: `qwen2.5:1.5b` fast lane + action normalization + escalation to `qwen2.5:3b`
- B: `qwen2.5:3b` only fast lane

Key observations:

- Action normalization (`tool|final` -> `tool`) reduced fallback significantly.
- At `concurrency=3`, A showed higher throughput and lower p50.
- At `concurrency=3`, B showed stronger tail latency (p90/p99) and slightly higher success rate.
- Best policy is conditional routing, not a single fixed model.

### Operational Policy (Recommended)

- Default mode: `A_standard` (cost/throughput oriented)
- Escalation mode: `B_stable` (tail/SLA oriented)
- Trigger to switch A -> B: tail latency or success-rate degradation
- Trigger to switch B -> A: recovery of tail latency and success-rate margin

Policy file:

- `configs/operational_policy_v01.json`

### Repro Commands

Run A/B with Ollama resource metrics:

```powershell
python scripts\run_conc3_ab_with_ollama_metrics_v01.py --runs 36 --concurrency 3 --out-base reports\research\theme_run_v01_conc3_ollama
```

Build markdown/csv summary from compare output:

```powershell
python scripts\build_compare_summary_v01.py --compare reports\research\theme_run_v01_conc3_ollama\compare.json --out-dir reports\research\theme_run_v01_conc3_ollama
```

Run 72h soak template:

```powershell
pwsh scripts\run_soak_72h_template_v01.ps1
```

## Minimal Aider Loop

`Aider + Ollama + nostall` の最小ループを試すためのランナーを追加しています。

1ファイル修正を最小単位にして、`aider` 実行結果と検証コマンド結果を JSON に保存します。

オフラインの疑似実行:

```powershell
python -m no_stall.research.research_loop.run_aider_ollama_nostall_loop_v01 `
  --task "README の typo を 1 行だけ直す" `
  --repo-root . `
  --target-files "README.md" `
  --verify-command "pytest -q tests/test_readme.py" `
  --offline-mock `
  --out-json reports/research/aider_ollama_nostall_loop_v01.json
```

実運用の最小例:

```powershell
python -m no_stall.research.research_loop.run_aider_ollama_nostall_loop_v01 `
  --task "no_stall/llm_client.py のログ文言だけを修正する" `
  --repo-root . `
  --target-files "no_stall/llm_client.py" `
  --verify-command "pytest -q tests/test_llm_adapter_v01.py" `
  --model "qwen2.5-coder:7b" `
  --max-iterations 2
```

主な確認項目:

- `final_success`
- `retry_count`
- `nostall_metrics.edit_precision_proxy`
- `local_certified_v01`

## Docker Bootstrap (runtime_fingerprint 連動)

このリポジトリには、`manifest.runtime_fingerprint` を起動時に検証してから NoStall を起動する Docker ブートストラップを追加しています。

追加ファイル:

- `Dockerfile`
- `.dockerignore`
- `scripts/docker_bootstrap.py`
- `scripts/docker_build.ps1`
- `scripts/docker_run.ps1`

### 1. イメージをビルド

```powershell
pwsh scripts/docker_build.ps1 -ImageName nostall-ai:local
```

### 2. コンテナ起動（検証なし）

```powershell
pwsh scripts/docker_run.ps1 -ImageName nostall-ai:local -Port 8000 -FingerprintPolicy off
```

### 3. コンテナ起動（manifest 照合）

```powershell
pwsh scripts/docker_run.ps1 `
  -ImageName nostall-ai:local `
  -Port 8000 `
  -ManifestPath reports/nostall_os/run/<your_manifest>.json `
  -FingerprintPolicy warn
```

`-FingerprintPolicy` の挙動:

- `off`: 検証を実施しない
- `warn`: 不一致を警告ログ出力して起動継続
- `strict`: 不一致時に起動を停止（非0終了）

