# ExecutionMini - Python + PowerShell完全対応

ExecutionMiniは、PythonとPowerShellのコードを安全に実行し、エラーがあれば自動修復するMiniです。

## 🚀 機能

- **Python実行**: `subprocess.run(["python", "-c", code])`
- **PowerShell実行**: `subprocess.run(["powershell", "-NoProfile", "-Command", code])`
- **安全な実行**: 一時ディレクトリで実行、タイムアウト制御（3秒）
- **自動修復**: エラーがあれば自動でコードを修復して再実行（最大3回）
- **完全ログ**: すべての試行結果を記録

## 📋 実装ファイル

```
mini_execution/
  ├── app.py              ← FastAPIエンドポイント
  ├── executor.py         ← 実行と再実行ロジック
  ├── sandbox.py          ← 安全な実行エンジン
  ├── repairer.py         ← エラー修復ロジック
  ├── profile.json        ← Mini自身のメタ情報
  └── __init__.py
```

## 🎯 使用方法

### 1. ExecutionMiniを起動

```powershell
cd Desktop\gemini_test\compression_project
python -m no_stall_ai.no_stall.minis.mini_execution.app
```

**期待される出力:** `Uvicorn running on http://127.0.0.1:8130`

### 2. 直接呼び出し（Python）

```powershell
irm "http://127.0.0.1:8130/execution/run" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"language": "python", "code": "print(1+1)"}'
```

### 3. 直接呼び出し（PowerShell）

```powershell
irm "http://127.0.0.1:8130/execution/run" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"language": "powershell", "code": "Write-Host \"Hello World\""}'
```

### 4. Commander経由（Python）

```powershell
irm "http://127.0.0.1:8200/commander/test_python" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"language": "python", "code": "print(1/0)"}'
```

### 5. Commander経由（PowerShell）

```powershell
irm "http://127.0.0.1:8200/commander/test_ps" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"language": "powershell", "code": "1/0"}'
```

## 📊 レスポンス例

### 成功時

```json
{
  "status": "ok",
  "success": true,
  "attempts": [
    {
      "attempt": 1,
      "code": "print(1+1)",
      "stdout": "2\n",
      "stderr": "",
      "returncode": 0,
      "success": true,
      "error": null
    }
  ],
  "final_code": "print(1+1)",
  "final_result": {
    "stdout": "2\n",
    "stderr": "",
    "returncode": 0,
    "success": true,
    "error": null
  }
}
```

### エラー修復時

```json
{
  "status": "ok",
  "success": true,
  "attempts": [
    {
      "attempt": 1,
      "code": "print(1/0)",
      "stdout": "",
      "stderr": "ZeroDivisionError: division by zero",
      "returncode": 1,
      "success": false,
      "error": null
    },
    {
      "attempt": 2,
      "code": "print(1)",
      "stdout": "1\n",
      "stderr": "",
      "returncode": 0,
      "success": true,
      "error": null
    }
  ],
  "final_code": "print(1)",
  "final_result": {
    "stdout": "1\n",
    "stderr": "",
    "returncode": 0,
    "success": true,
    "error": null
  }
}
```

## 🔧 パラメータ

### ExecutionRequest

- `language` (必須): `"python"` または `"powershell"`
- `code` (必須): 実行するコード
- `timeout` (オプション): タイムアウト（秒、デフォルト: 3.0）
- `max_attempts` (オプション): 最大試行回数（デフォルト: 3）

## 🎯 期待される動作

### 「コードテストしたい」→ 自動ルート

1. Commanderが`operation: "test_python"`または`"test_ps"`を受け取る
2. Routerが`role: "execution"`のMiniを選択
3. ExecutionMiniがコードを実行
4. エラーがあれば自動修復
5. 結果を返却

**→ NoStallの「止まらない」精神をそのまま搭載**

## 🔍 トラブルシューティング

### ExecutionMiniが起動しない

- Pythonパスが正しいか確認
- ポート8130が使用中でないか確認
- エラーログを確認

### コードが実行されない

- コードの構文エラーを確認
- タイムアウトが短すぎないか確認（デフォルト3秒）
- サンドボックスの権限を確認

### 自動修復が動作しない

- `repairer.py`のLLM統合が完了しているか確認
- エラーログを確認

## 📝 次のステップ

1. **LLM統合**: `repairer.py`にLLMを使った高度な修復機能を追加
2. **実行履歴**: 実行ログを保存して履歴管理
3. **パフォーマンス最適化**: 実行速度の向上







