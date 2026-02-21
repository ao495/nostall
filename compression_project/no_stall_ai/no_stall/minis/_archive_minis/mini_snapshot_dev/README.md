# DevSnapshotMini - 動作確認ガイド

DevSnapshotMiniは、NoStall開発の世界状態をスナップショットとして記録するMiniです。

## 🚀 動作確認手順

### STEP 1: DevSnapshotMiniを起動

別ターミナルで実行：

```powershell
cd Desktop\gemini_test\compression_project
python -m no_stall_ai.no_stall.minis.mini_snapshot_dev.app
```

**期待される出力:**
```
INFO:     Started server process [xxxxx]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8120 (Press CTRL+C to quit)
```

**→ 正常起動すれば 8120 番ポートで Listen しているはず。**

### STEP 2: スナップショットを1回手動で生成

```powershell
irm "http://127.0.0.1:8120/snapshot_dev/run" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{}'
```

**成功時の期待レスポンス:**

```json
{
  "status": "ok",
  "saved_to": "no_stall_ai/no_stall/output/snapshot/snapshot_2025-11-21_18-31.json",
  "summary": {
    "phase": "implementation",
    "scope": "router",
    "elite_count": 0,
    "retired_count": 0,
    "next_step": "Router × Future scoreの動作検証"
  },
  "paths": {
    "json": "no_stall_ai/no_stall/output/snapshot/snapshot_2025-11-21_18-31.json",
    "last_snapshot": "no_stall_ai/no_stall/output/snapshot/last_snapshot.json",
    "markdown": "no_stall_ai/no_stall/output/snapshot/snapshot_2025-11-21_18-31.md",
    "last_markdown": "no_stall_ai/no_stall/output/snapshot/last_snapshot.md"
  }
}
```

**生成されるファイル:**
- `no_stall_ai/no_stall/output/snapshot/snapshot_YYYY-MM-DD_HH-MM.json` - タイムスタンプ付きJSON
- `no_stall_ai/no_stall/output/snapshot/snapshot_YYYY-MM-DD_HH-MM.md` - タイムスタンプ付きMarkdown
- `no_stall_ai/no_stall/output/snapshot/last_snapshot.json` - 最新版JSON（常に上書き）
- `no_stall_ai/no_stall/output/snapshot/last_snapshot.md` - 最新版Markdown（常に上書き）

### STEP 3: AutoMaintainer経由で「自動スナップショット」が走るか確認

```powershell
$body = @{ max_new_minis = 1 } | ConvertTo-Json
irm "http://127.0.0.1:8200/commander/auto_maintain" `
  -Method POST `
  -ContentType "application/json" `
  -Body $body
```

**レスポンスの最後に以下が含まれていれば成功:**

- `snapshot_saved_to` - スナップショットの保存先
- `snapshot_summary` - スナップショットのサマリー

**期待されるレスポンス:**

```json
{
  "status": "ok",
  "report": {
    "suggestions_count": 0,
    "improve_result": {...},
    "synergy_result": {...},
    "evolution_result": {...}
  },
  "snapshot_saved_to": "no_stall_ai/no_stall/output/snapshot/snapshot_2025-11-21_18-31.json",
  "snapshot_summary": {
    "phase": "implementation",
    "scope": "router",
    "elite_count": 0,
    "retired_count": 0,
    "next_step": "Router × Future scoreの動作検証"
  }
}
```

## 🧪 自動テストスクリプト

動作確認を自動化するスクリプトも用意されています：

```powershell
python -m no_stall_ai.no_stall.scripts.test_snapshot_mini
```

このスクリプトは以下を自動で確認します：
1. DevSnapshotMiniのヘルスチェック
2. スナップショット生成
3. ファイルの存在確認
4. AutoMaintainer統合

## ✅ 動作確認チェックリスト

- [ ] DevSnapshotMiniが起動している（ポート8120）
- [ ] 手動でスナップショット生成が成功する
- [ ] JSONファイルとMarkdownファイルが生成される
- [ ] AutoMaintainer経由でスナップショットが自動生成される
- [ ] レスポンスに`snapshot_saved_to`と`snapshot_summary`が含まれる

## 🎯 このチェックが終われば...

- ✅ 年末調整アプリに戻っても迷子ゼロ
- ✅ 大規模変更前に「一区切り」を即保存
- ✅ NoStallの進化ラインが時系列で残る
- ✅ 未来予測＆進化のテストにも使える

開発規模が巨大化した今、これがあるだけで **認知負荷を7割くらい削れる**。

## 🔧 トラブルシューティング

### DevSnapshotMiniが起動しない

- Pythonパスが正しいか確認
- ポート8120が使用中でないか確認
- エラーログを確認

### スナップショットが生成されない

- 出力ディレクトリの権限を確認
- `no_stall_ai/no_stall/output/snapshot/` ディレクトリが作成されているか確認

### AutoMaintainer統合が動作しない

- Commander APIが起動しているか確認（ポート8200）
- DevSnapshotMiniが起動しているか確認（ポート8120）
- ネットワーク接続を確認

## 📝 次のステップ

動作確認が完了したら、以下の機能拡張が可能です：

1. **ログ統合** - より詳細な進捗情報の収集
2. **差分比較** - 前回のスナップショットとの差分表示
3. **復元機能** - 過去のスナップショットから状態を復元







