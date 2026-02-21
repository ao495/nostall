# Step4 動作確認コマンド

## 概要

Step4で実装した3段階パイプライン（Clarify → Commit → Finalize）の動作確認用コマンドです。

## 前提条件

1. Hub APIが起動している（`http://127.0.0.1:8100`）
2. Commander APIが起動している（`http://127.0.0.1:8200`）
3. 以下のMiniが登録されている：
   - Clarify Mini（abilities: ["clarify"]）
   - Commit Mini（abilities: ["commit"]）
   - Finalize Mini（abilities: ["finalize"]）

## 動作確認コマンド

### 1. Relay API経由で3段階パイプラインを実行

```bash
# PowerShell版
irm "http://127.0.0.1:8200/commander/relay" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{
    "text": "昨日AI会議で3つの改善案が出ました。1つ目はパフォーマンス向上、2つ目はユーザー体験の改善、3つ目はセキュリティ強化です。",
    "operation": "summarize"
  }'
```

```bash
# curl版（Linux/Mac/Git Bash）
curl -X POST "http://127.0.0.1:8200/commander/relay" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "昨日AI会議で3つの改善案が出ました。1つ目はパフォーマンス向上、2つ目はユーザー体験の改善、3つ目はセキュリティ強化です。",
    "operation": "summarize"
  }'
```

### 2. 期待されるレスポンス形式

```json
{
  "status": "ok",
  "resolved_at": "commander.clarify_commit_finalize",
  "result": {
    "status": "ok",
    "stage": {
      "clarify": {
        "status": "ok",
        "mini_id": "mini_clarify_xxx",
        "clarify_needed": false,
        "questions_count": 0,
        "elapsed_ms": 123.45
      },
      "commit": {
        "status": "ok",
        "mini_id": "mini_commit_xxx",
        "result_length": 150,
        "elapsed_ms": 456.78
      },
      "finalize": {
        "status": "ok",
        "mini_id": "mini_finalize_xxx",
        "quality": 0.98,
        "notes_count": 0,
        "elapsed_ms": 234.56
      }
    },
    "result": "人間に読みやすい整った文章",
    "operation": "summarize",
    "_metrics": {
      "pipeline_elapsed_ms": 814.79,
      "clarify_mini": "mini_clarify_xxx",
      "commit_mini": "mini_commit_xxx",
      "finalize_mini": "mini_finalize_xxx"
    }
  },
  "history": [
    {
      "level": "connectivity.check",
      "status": "ok",
      "timestamp": "2025-01-XX..."
    },
    {
      "level": "commander.clarify_commit_finalize",
      "status": "ok",
      "timestamp": "2025-01-XX...",
      "detail": {
        "stage": {...},
        "result": "...",
        "operation": "summarize",
        "metrics": {...}
      }
    }
  ],
  "used_strategy": "pipeline",
  "selected_mini_ids": [
    "mini_clarify_xxx",
    "mini_commit_xxx",
    "mini_finalize_xxx"
  ],
  "stage": {
    "clarify": {...},
    "commit": {...},
    "finalize": {...}
  }
}
```

### 3. 確認ポイント

1. **ステージ情報**: `result.stage`に`clarify`、`commit`、`finalize`の3つのステージ情報が含まれている
2. **Mini ID**: 各ステージで選択されたMini IDが記録されている
3. **処理時間**: 各ステージの`elapsed_ms`が記録されている
4. **最終結果**: `result.result`にFinalizeで整形された最終結果が含まれている
5. **パイプライン全体の処理時間**: `result._metrics.pipeline_elapsed_ms`が記録されている

### 4. ログ確認

Commander APIのログで以下のようなログが出力されることを確認：

```
[Pipeline] Step A: Clarify - Checking for missing information
[Pipeline] Selected ClarifyMini: mini_clarify_xxx (load=0)
[Pipeline] Clarify completed: needed=False, questions=0, elapsed_ms=123.45
[Pipeline] Step B: Commit - Executing main task
[Pipeline] Selected CommitMini: mini_commit_xxx (load=0)
[Pipeline] Commit completed: result_length=150, elapsed_ms=456.78
[Pipeline] Step C: Finalize - Polishing result
[Pipeline] Selected FinalizeMini: mini_finalize_xxx (load=0)
[Pipeline] Finalize completed: quality=0.98, elapsed_ms=234.56
[Pipeline] Pipeline completed: total_elapsed_ms=814.79
[RelayManager] Selected ClarifyMini: mini_clarify_xxx
[RelayManager] Selected CommitMini: mini_commit_xxx
[RelayManager] Selected FinalizeMini: mini_finalize_xxx
[RelayManager] Pipeline stages - Clarify: ok (123.45ms), Commit: ok (456.78ms), Finalize: ok (234.56ms)
[RelayManager] Resolved at Level 1 (Clarify → Commit → Finalize Pipeline) in 814.79ms
```

## トラブルシューティング

### Finalize Miniが利用できない場合

Finalize Miniが登録されていない場合、以下のようなレスポンスが返されます：

```json
{
  "result": {
    "stage": {
      "finalize": {
        "status": "skipped",
        "reason": "No FinalizeMini available"
      }
    }
  }
}
```

この場合、Commitの結果がそのまま返されます。

### Finalize Miniを起動する

```bash
# Finalize Miniを起動
cd Desktop/gemini_test/compression_project/no_stall_ai
python -m no_stall_ai.no_stall.mini_services.finalize_mini
```

または環境変数を設定：

```bash
$env:MINI_ID="mini_finalize_default"
$env:MINI_PORT="8501"
python -m no_stall_ai.no_stall.mini_services.finalize_mini
```

