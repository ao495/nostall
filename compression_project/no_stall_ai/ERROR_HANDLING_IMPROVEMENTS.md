# NoStall API Error Handling Improvements

## 問題の根本原因

ユーザーが報告した「Error handling model response」エラーは、以下の原因で発生していました：

1. **エラーハンドリング不足**: `nostall_local_engine.py` の `call_local_model()` 関数が詳細なエラー処理をしていない
2. **接続エラー情報の欠落**: Ollama への接続失敗時に、ユーザーに有用なエラーメッセージが返されていない  
3. **タイムアウト処理の不十分**: モデルが応答しない場合の適切な通知がない

## 実装した改善

### 1. nostall_local_engine.py の `call_local_model()` 関数を改善

**改善内容:**
- `requests.exceptions.ConnectionError`: Ollama サーバーに接続できないときの明確なエラーメッセージ
- `requests.exceptions.Timeout`: タイムアウト時に設定されたタイムアウト値を含めたメッセージ
- `requests.exceptions.HTTPError`: HTTP エラーの詳細情報を含める
- `json.JSONDecodeError`: レスポンスパースエラーの詳細情報を含める
- すべてのエラーをログに記録して、デバッグを容易にする

**コード例:**
```python
try:
    response = requests.post(...)
    response.raise_for_status()
    ...
except requests.exceptions.ConnectionError as e:
    append_engine_log(f"[call_local_model] Connection error: {OLLAMA_API_BASE} - {str(e)}")
    raise Exception(f"Cannot connect to Ollama at {OLLAMA_API_BASE}. Is Ollama running? Error: {str(e)}")
except requests.exceptions.Timeout as e:
    append_engine_log(f"[call_local_model] Timeout: {model} did not respond within {timeout}s")
    raise Exception(f"Model {model} timed out after {timeout}s. Error: {str(e)}")
...
```

### 2. api_server.py の `/v1/chat/completions` エンドポイントを改善

**改善内容:**
- より詳細なエラーメッセージをクライアントに返す
- `ConnectionError`: Ollama サーバーが起動していない可能性を示唆
- `Timeout`: タイムアウト値を含める
- その他のエラー: エラーの種類を明確に区別

**ユーザーへの通知メッセージ例:**
```
Connection error: Could not reach Ollama at http://localhost:11434. 
Make sure Ollama service is running.
```

### 3. 診断ツールの追加 (`diagnose_connection.py`)

新しい診断スクリプトを `diagnose_connection.py` として追加しました。これにより、ユーザーは以下を確認できます：

1. ✅ Ollama サービスが起動しているか
2. ✅ API サーバーが起動しているか
3. ✅ モデルが利用可能か  
4. ✅ チャット完成がエンドツーエンドで機能するか

## 使用方法

### 1. 診断ツールを実行

```bash
# Ollama と API Server が起動していることを確認してから実行
python diagnose_connection.py
```

このツールは以下の情報を提供します：
- Ollama サービスの状態
- 利用可能なモデル一覧
- API Server の状態
- 実際のチャット完成テスト
- トラブルシューティングの提案

### 2. エラーが発生した場合

改善されたエラーメッセージが詳細な情報を提供するようになりました：

**エラー例 1: Ollama が起動していない場合**
```
Connection error: Could not reach Ollama at http://localhost:11434. 
Is Ollama running? Error: [Errno 10061] No connection could be made because 
the target machine actively refused it
```

→ 対応: `ollama serve` コマンドで Ollama を起動

**エラー例 2: モデルがタイムアウトしている場合**
```
Model qwen2.5-coder:1.5b-instruct timed out after 30s.
```

→ 対応: メモリが不足している可能性があります。他のアプリケーションを終了するか、より小さいモデルを使用してください

**エラー例 3: モデルが見つからない場合**
```
Model API error: 404 Not Found
```

→ 対応: `ollama pull qwen2.5-coder:1.5b-instruct` でモデルをダウンロード

## API レスポンスの改善

### Before
```json
{
  "choices": [{
    "message": {
      "content": "[Local model unavailable: ...]"
    }
  }]
}
```

### After
```json
{
  "choices": [{
    "message": {
      "content": "[Connection error: Could not reach Ollama at http://localhost:11434. Make sure Ollama service is running. (...)]"
    },
    "finish_reason": "error"
  }]
}
```

## ログの確認

詳細なエラー情報はログファイルに記録されます：

```bash
# engine logs
.nostall/logs/engine.log

# API server logs (terminal に出力)
# python api_server.py を実行している terminal を確認
```

## 次のステップ

1. **診断ツールを実行**: `python diagnose_connection.py`
2. **エラーメッセージを確認**: より詳細な情報が表示されるようになりました
3. **対応策を実施**: エラーメッセージの提案に従ってください
4. **テスト**: 診断ツールで検証

## 技術的詳細

### error.log の利用

すべてのエラーは `.nostall/logs/engine.log` に、タイムスタンプ付きで記録されます：

```
[2026-02-15T10:30:45.123456+00:00] [call_local_model] Connection error: http://localhost:11434/api/generate - [Errno 10061] No connection could be made...
```

これにより、問題発生時刻と詳細なエラーコンテキストにより、デバッグが容易になります。

## 互換性

この改善は既存の API インターフェース（OpenAI 互換形式）を変更せず、エラーメッセージの品質のみを向上させています。既存の統合は引き続き動作します。
