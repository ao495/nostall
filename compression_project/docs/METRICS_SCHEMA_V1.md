# NoStall Pipeline Metric v1（正式版）

このスキーマは、Commander→AutoTuner→Mini自然淘汰 すべての土台になります。

## スキーマ定義

```jsonc
{
  "timestamp": "2025-11-16T15:40:12.903Z",
  "request_id": "uuid",
  "operation": "summarize",
  
  // clarify phase
  "clarify_needed_initial": true,
  "clarify_loops": 1,
  "clarify_mini_id": "mini_0c0e3104",
  
  // commit phase
  "commit_attempts": 1,
  "commit_mini_id": "mini_b92215e7",
  
  // result / success
  "success": true,
  "error_type": null,
  
  // performance
  "latency_ms": 77.51,
  
  // drift regularization (Multi-Clarify Projection)
  "drift_score": 0.1234,
  "drift_flag": false,
  "drift_projection_count": 2
}
```

## フィールド説明

- `timestamp`: ISO 8601形式のUTCタイムスタンプ
- `request_id`: リクエストごとの一意ID（UUID）
- `operation`: 実行された操作（"summarize", "clarify", "commit" など）
- `clarify_needed_initial`: 初期判定でclarifyが必要だったか
- `clarify_loops`: clarify処理の実行回数
- `clarify_mini_id`: 使用されたclarify miniのID
- `commit_attempts`: commit処理の試行回数
- `commit_mini_id`: 使用されたcommit miniのID
- `success`: パイプライン全体の成功/失敗
- `error_type`: エラーの種類（成功時はnull）
- `latency_ms`: パイプライン全体のレイテンシ（ミリ秒）
- `drift_score`: 推論がどれだけ元の意図からドリフトしたか（0.0〜1.0、nullの場合は未計測）
- `drift_flag`: drift_scoreが0.4以上の場合true（意味の崩壊が検知された）
- `drift_projection_count`: Multi-Clarify Projectionで取得した投影数

## 用途

このフォーマットは以下に流用可能：

- Mini大量生産・淘汰
- AutoTuner の weight 学習
- PDCA監視
- 可視化ダッシュボード
- 企業PoCの説明資料

すべてに流用可能な"統一データ"として固定。

