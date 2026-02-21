# 未来を見るRouterの動作確認ガイド

このガイドでは、「未来を見るRouter」が正常に動作しているかを確認する方法を説明します。

## 📋 確認項目

以下の3つの項目を確認します：

1. **Routerが未来スコアを読んでいるかの確認**
2. **profile.jsonにfuture_growth_scoreが入っているか確認**
3. **AutoMaintainerを一回走らせて未来反映の動作を確認**

## 🚀 実行方法

### 前提条件

- Hub APIが起動している（ポート8100）
- Commander APIが起動している（ポート8200）
- 少なくとも1つのMiniが登録されている

### 実行コマンド

```powershell
# プロジェクトルートから実行
python -m no_stall_ai.no_stall.scripts.check_future_router
```

または、直接実行：

```powershell
cd Desktop\gemini_test\compression_project\no_stall_ai\no_stall\scripts
python check_future_router.py
```

## ✅ 1. Routerが未来スコアを読んでいるかの確認

### 手動確認方法

Commander APIにリクエストを送信：

```powershell
irm "http://127.0.0.1:8200/commander/run" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{ "text": "テストです", "operation": "summarize" }'
```

### 期待するログ

Hub APIのログファイル（`no_stall_ai/logs/hub_api.log`）に以下のようなログが出力されることを確認：

```
[Router] mini_commit_001: base=0.92 synergy=0.31 state=1.0 future=0.15 → score=2.85
[Router] mini_commit_004: base=0.80 synergy=0.44 state=1.0 future=0.05 → score=2.40
[Router] Selected: mini_commit_001 (future boost +0.18)
```

### 確認ポイント

- ✅ `future=0.xx` の値が表示されている
- ✅ `future boost +0.xx` のログが表示されている
- ✅ 複数の候補が表示されている

## ✅ 2. profile.jsonにfuture_growth_scoreが入っているか確認

### 手動確認方法

Miniフォルダのprofile.jsonを確認：

```powershell
# 例: mini_commit_001のprofile.jsonを確認
Get-Content "no_stall_ai\no_stall\minis\mini_commit_001\profile.json" | ConvertFrom-Json | ConvertTo-Json -Depth 10
```

### 期待する構造

```json
{
  "fitness": {
    "effective_fitness": 0.88,
    "future_growth_score": 0.14
  }
}
```

### 確認ポイント

- ✅ `fitness.future_growth_score` が存在する
- ✅ 値が 0.0〜0.3 くらいの範囲にある
- ✅ `fitness.effective_fitness` も存在する

## ✅ 3. AutoMaintainerを一回走らせて未来反映の動作を確認

### 手動確認方法

AutoMaintainerエンドポイントにリクエストを送信：

```powershell
$body = @{ max_new_minis = 1 } | ConvertTo-Json
irm "http://127.0.0.1:8200/commander/auto_maintain" `
  -Method POST `
  -ContentType "application/json" `
  -Body $body
```

### 期待するレスポンス構造

```json
{
  "status": "ok",
  "prediction_summary": {
    "fitness": {
      "current": 0.78,
      "predicted": 0.83
    }
  },
  "evolution_result": {
    "avg_future_growth": 0.12
  }
}
```

### 確認ポイント

- ✅ `prediction_summary.fitness.current` が存在する
- ✅ `prediction_summary.fitness.predicted` が存在する
- ✅ `evolution_result.avg_future_growth` が存在する
- ✅ Routerログにもfutureが表示されている

## 🔍 トラブルシューティング

### Routerログにfutureが表示されない場合

1. `routing_config.py` が正しくインポートされているか確認
2. `W_FUTURE` の値が1.0より大きいか確認（デフォルト: 1.2）
3. Miniのprofile.jsonに`future_growth_score`が存在するか確認

### profile.jsonにfuture_growth_scoreが存在しない場合

1. Evolutionエンジンが実行されているか確認
2. Predictorが未来スコアを計算しているか確認
3. profile.jsonの保存処理が正常に動作しているか確認

### AutoMaintainerエンドポイントが見つからない場合

1. Commander APIが起動しているか確認
2. `/commander/auto_maintain` エンドポイントが実装されているか確認
3. エラーログを確認

## 📝 関連ファイル

- `no_stall_ai/no_stall/hub_api.py` - Routerの実装
- `no_stall_ai/no_stall/routing_config.py` - 未来スコア取得の実装
- `no_stall_ai/no_stall/scripts/check_future_router.py` - 動作確認スクリプト

## 🎯 次のステップ

動作確認が完了したら、以下の機能を検討できます：

1. **W_FUTURE（未来重み）のチューニング**
2. **未来スコアと相性のいいMini自動生成（未来型Mini）**
3. **予測グラフをダッシュボードへ統合（未来曲線の可視化）**
4. **Mini間の未来相性（未来版synergy）**










