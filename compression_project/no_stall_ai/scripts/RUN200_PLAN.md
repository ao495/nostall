# RUN200 計画書 — NoStall OS (law_scale=0.25)

目的
- law_scale=0.25 を正式採用した状態で 200 サイクル実行し、長期挙動を観測する。

出力先
- 各サイクルの詳細: `artifacts/run200/cycle_<000>.json`
- scheduler プラン: `artifacts/run200/scheduler_cycle_<000>.json`
- run-level summary: `artifacts/run200/summary.json`
- 集計・プロット: `artifacts/run200/plots/`

主要観測項目（周期ごと・時系列で保存）
1. drift / zero_inference
  - `row.zero_inference.sensors.drift`
  - `row.zero_inference_refine_summary.final_drift`
  - `row.zero_inference_refine_summary.drift_delta`
2. forecast 系
  - `row.forecast_summary` 全項目 (`drift`, `heal_factor`, `mode`, `bias`, `confidence`, `law_bias`)
  - `row.goal_evolution.drift_forecast`（詳細）
3. scheduler / heal
  - `decision_trace.heal_info` (`heal_priority`, `law_influence`, `forecast_influence`)
  - `decision_trace.heal_priority`（冗長保存）
4. reasoning / mode 分布
  - `row.reasoning_tracks.adopted`
  - `row.goal_evolution.mode` / `row.goal_evolution.fitness_score`
5. meta-policy 指標
  - `row.decision_trace.weights` 各項
  - `row.meta_policy.signals`（探索/安定性圧など）
6. bias 学習
  - `drift_forecast` の `bias_correction`, `model_last_alpha`
  - `no_stall/scheduler/drift_forecast_state.json` の時系列スナップ（開始/中間/終了でコピー）

集計・可視化（実行後自動生成）
- 時系列プロット（PNG）
  - drift, final_drift, drift_delta（全体・zoom windows）
  - forecast_drift, forecast_confidence
  - bias_correction (online), model_last_alpha
  - heal_priority と law_influence の同時プロット
- モード分布ヒストグラム（reasoning / goal modes）
- 各 scale 比較（今回固定だが将来的比較用に出力）
- アラート一覧（閾値超過）
  - drift > 0.6 連続 5 サイクル → 警告
  - heal_priority の変動幅 > 0.5 → 注意

実装上の注意
- 各サイクル出力は必ず `artifacts/run200/cycle_<000>.json` に追記／保存すること。
- 解析スクリプトは `scripts/aggregate_run200.py` / `scripts/plot_run200.py` を用意する。
- long-run を回す前に `scripts/run200_dryrun.py` で 5 サイクル検証を行う。

実行フロー（提案）
1. `scripts/run200_dryrun.py` を実行（5 cycles）→ 出力を検証
2. `scripts/run200_runner.py` を実行（200 cycles）→ `artifacts/run200/` に出力
3. `scripts/aggregate_run200.py` を実行 → `artifacts/run200/summary.json` を生成
4. `scripts/plot_run200.py` を実行 → `artifacts/run200/plots/` にPNGを出力
5. レポート作成（自動で `artifacts/run200/report.md`）

次のアクション
- 私が `scripts/run200_dryrun.py` と `scripts/run200_runner.py` を作成しますか？（はい/いいえ）
