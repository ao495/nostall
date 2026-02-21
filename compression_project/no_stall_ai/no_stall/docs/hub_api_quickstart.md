# Hub API クイックスタートガイド

## 🚀 3分でHub APIを起動

### ステップ1: Hub APIの起動

```bash
# 方法1: スクリプトから起動（推奨）
python -m no_stall.scripts.start_hub_api

# 方法2: 直接uvicornで起動
uvicorn no_stall_ai.no_stall.hub_api:app --host 127.0.0.1 --port 8100 --reload
```

成功時のログ例:
```
INFO:     Uvicorn running on http://127.0.0.1:8100 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

### ステップ2: Hub APIの状態確認

別のターミナルで:

```bash
# 状態チェックスクリプトを使用
python -m no_stall.scripts.check_hub_status

# または直接curlで確認
curl http://127.0.0.1:8100/
curl http://127.0.0.1:8100/health
curl http://127.0.0.1:8100/api/minis/list
```

期待される出力:
```
✅ ルート (/): OK
✅ ヘルスチェック (/health): OK
✅ Mini一覧 (/api/minis/list): OK
```

### ステップ3: Commander統合の実行

Hub APIが起動したら:

```bash
python -m no_stall.scripts.commander_integration
```

### ステップ4: 統合テストの実行

```bash
python -m no_stall.tests.test_upper_layer_minis_integration
```

## 📋 エンドポイント一覧

### 基本エンドポイント

- `GET /` - ルートエンドポイント（Hub APIの情報）
- `GET /health` - ヘルスチェック
- `GET /api/minis/list` - 登録済みMini一覧
- `GET /api/minis/status` - Mini状態取得
- `POST /api/minis/register` - Mini登録
- `POST /api/minis/handshake` - Miniハンドシェイク
- `POST /api/minis/task` - Miniにタスク送信
- `POST /api/minis/dispatch` - 最適なMiniに自動タスク転送

### Commander用エンドポイント

- `GET /commander/minis/status` - Commander用Mini状態取得

## 🔧 トラブルシューティング

### ポート8100が既に使用されている

```bash
# Windowsの場合
netstat -ano | findstr :8100

# Linux/Macの場合
lsof -i :8100
```

別のポートを使用する場合:
```bash
uvicorn no_stall_ai.no_stall.hub_api:app --host 127.0.0.1 --port 8101
```

### インポートエラーが発生する

プロジェクトルートを確認:
```bash
# プロジェクトルートに移動
cd Desktop/gemini_test/compression_project

# Pythonパスを確認
python -c "import sys; print('\n'.join(sys.path))"
```

### Hub APIが起動しない

1. 必要なパッケージがインストールされているか確認:
   ```bash
   pip install fastapi uvicorn
   ```

2. ログを確認:
   - エラーメッセージを確認
   - ポートが使用可能か確認

## 🎯 次のステップ

Hub APIが正常に起動したら:

1. **上位3Miniの起動**:
   ```bash
   python -m no_stall.scripts.start_upper_layer_minis --background
   ```

2. **Commander統合**:
   ```bash
   python -m no_stall.scripts.commander_integration
   ```

3. **統合テスト**:
   ```bash
   python -m no_stall.tests.test_upper_layer_minis_integration
   ```

## 📚 関連ドキュメント

- [上位3Mini統合ガイド](./upper_layer_minis_integration.md)
- [Hub API リファレンス](../hub_api.py)







