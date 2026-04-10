# Update Promotion Gate V01 Completion Memo

## Completion Status
- `update_promotion_gate_v01` は判定専用レイヤーとして completed candidate 相当。
- 役割は promotion input から `go/hold/candidate` を返すことに限定。

## What V01 Does
- `evaluate_update_promotion_gate(...)`
  - 入力: promotion input JSON 相当
  - 出力: `update_id / decision / reason / source / generated_at / input_summary`
- `evaluate_update_promotion_gate_from_file(...)`
  - 入力ファイルを読み、判定結果JSONを出力する。

## Decision Order (Fixed)
1. `sample_count` が閾値未満 → `candidate` (`sample_count_below_threshold`)
2. `regression_rate` が閾値超過 → `hold` (`regression_rate_above_threshold`)
3. `improvement_rate` が閾値以上 → `go` (`improvement_rate_meets_threshold`)
4. それ以外 → `candidate` (`improvement_rate_below_threshold`)

## Metrics Used (v01)
- `sample_count`
- `improvement_rate`
- `regression_rate`

## Boundary / Non-Scope
- `apply_update()` 実行なし
- `rollback_update()` 実行なし
- 複数update比較なし
- 学習・閾値自動最適化なし
- GitHub/PR連携なし

## Threshold Responsibility
- v01 は固定閾値ベースの単純判定のみ担当。
- 閾値調整戦略や動的最適化は別レイヤー責務。

## input_summary Positioning
- 監査・説明可能性のため、判定に使った入力要約を返す。
- 判定ロジックそのものを拡張せず、観測可能性のみを確保する。

## Verified Evidence
- `tests/test_update_promotion_gate_v01.py` で `5 passed`。
- 検証項目:
  - サンプル不足で `candidate`
  - 回帰高で `hold`
  - 改善率十分で `go`
  - 改善率不足で `candidate`
  - ファイル入出力結果の保存

## Next Expansion Candidates (Not Started)
- gate判定結果の観測メモ化
- apply手前の手動承認レイヤー
- gate結果履歴の集約レポート
