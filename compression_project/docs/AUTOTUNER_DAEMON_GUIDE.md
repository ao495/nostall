# AutoTuner Daemon ガイド

## 概要

AutoTuner Daemon は、NoStall クラスタの自動進化を実現する常駐プロセスです。

定期的にメトリクスを読み取り、Mini のスコアを計算し、`routing_profiles.json` を自動更新することで、クラスタ全体が自動的に最適化され続けます。

## 動作原理

1. **メトリクス収集**: `pipeline_metrics.jsonl` から最新のメトリクスを読み込む
2. **統計計算**: 各 Mini の成功率、エラー率、平均レイテンシを計算
3. **スコアリング**: Clarify/Commit それぞれの評価関数でスコアを計算
4. **正規化**: スコアを正規化して weight（出番割合）に変換
5. **プロファイル更新**: `routing_profiles.json` を自動更新
6. **自然淘汰**: 性能の悪い Mini は weight が 0 に近づき、優秀な Mini は出番が増える

## 使用方法

### 基本的な起動

```powershell
# 60秒間隔で実行（デフォルト）
python -m no_stall_ai.no_stall.autotuner.auto_daemon

# 30秒間隔で実行
python -m no_stall_ai.no_stall.autotuner.auto_daemon --interval 30

# PowerShell スクリプトから起動
.\scripts\start_autotuner_daemon.ps1
```

### 推奨設定

- **開発環境**: `--interval 30` (30秒)
- **本番環境**: `--interval 60` (60秒) または `--interval 120` (2分)

## 動作確認

### 1. デーモンを起動

```powershell
python -m no_stall_ai.no_stall.autotuner.auto_daemon --interval 60
```

### 2. パイプラインを実行してメトリクスを生成

```powershell
# 複数のリクエストを送信
.\scripts\generate_test_metrics.ps1
```

### 3. デーモンのログを確認

デーモンは以下のようなログを出力します：

```
[Cycle 1] Checking metrics...
[AutoDaemon] Loaded 10 metrics
[AutoDaemon] Updating routing profiles...
[AutoDaemon] Weights updated:
{
  "clarify": {
    "mini_clarify_001": 1.0
  },
  "commit": {
    "mini_commit_001": 1.0
  }
}
```

### 4. routing_profiles.json の変化を確認

```powershell
type .\config\routing_profiles.json
```

## 効果

### 自動最適化

- 使えば使うほど精度が上がる
- 性能の悪い Mini は自然淘汰される
- 優秀な Mini は出番が増える

### 自然選択

- Mini Manager と組み合わせれば規模拡大が簡単
- プラグイン型で Mini を追加する = 突然変異
- 突然変異 → 評価 → 選択 のサイクルが自動化

## 注意事項

- デーモンは Ctrl+C で停止できます
- 停止しても既存の Mini プロセスは動作し続けます
- `routing_profiles.json` の変更は Commander の再起動または設定再読み込みで反映されます

## 次のステップ

AutoTuner Daemon が動作したら、次は：

1. **Mini 淘汰ルール**: 自然選択の完全自動化
2. **可視化ダッシュボード**: クラスタの進化を可視化
3. **アラート機能**: 異常な Mini を検出して通知














