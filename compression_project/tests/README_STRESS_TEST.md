# Stress Test Runner 使用ガイド

## 概要

`stress_test_runner.py` は、NoStall Commander API のストレステストを実行するためのツールです。
接続確認・導通チェック・ストレステスト・Chaos テストを実行できます。

## 使用方法

### 基本的な使い方

```bash
# Connectivity テスト（10回）
python tests/stress_test_runner.py connectivity --count 10

# Relay テスト（20回）
python tests/stress_test_runner.py relay --count 20

# Chaos テスト（ClarifyMini を停止してから実行）
python tests/stress_test_runner.py chaos --scenario clarify_mini --count 5
```

### オプション

#### 共通オプション

- `--base-url`: Commander API のベースURL（デフォルト: `http://127.0.0.1:8200/commander`）
- `--count`: テスト回数（デフォルト: 10）
- `--timeout`: タイムアウト（秒）
- `--save-format`: 結果の保存形式（`json`, `csv`, `both`）（デフォルト: `json`）

#### Connectivity テスト

```bash
python tests/stress_test_runner.py connectivity \
    --count 10 \
    --base-url http://127.0.0.1:8200/commander \
    --connectivity-timeout 3.0 \
    --save-format json
```

#### Relay テスト

```bash
python tests/stress_test_runner.py relay \
    --count 20 \
    --base-url http://127.0.0.1:8200/commander \
    --relay-timeout 5.0 \
    --text "テストメッセージ" \
    --save-format both
```

#### Chaos テスト

Chaos テストは、ユーザーが手動で障害を発生させるテストです。

**シナリオ:**

- `clarify_mini`: ClarifyMini を停止するテスト
- `commit_mini`: CommitMini を停止するテスト
- `hub`: Hub API を停止するテスト

**実行例:**

```bash
# ClarifyMini を停止してから実行
python tests/stress_test_runner.py chaos \
    --scenario clarify_mini \
    --count 5 \
    --save-format json
```

実行すると、プロンプトが表示されます：
```
⚠️  重要: ClarifyMini を停止してから Enter キーを押してください。
>>> Enter キーを押して続行...
```

## 結果の保存

テスト結果は `tests/logs/` ディレクトリに保存されます。

- JSON 形式: `{test_name}_{timestamp}.json`
- CSV 形式: `{test_name}_{timestamp}.csv`

## 失敗パターンの収集

テスト結果には、以下の失敗パターンが自動的に収集されます：

- `timeout`: タイムアウトエラー
- `connection_error`: 接続エラー
- `status_error`: status:error レスポンス

## 出力例

```
[14:30:15] [INFO] ============================================================
[14:30:15] [INFO] ConnectivityCheck 連続テスト開始
[14:30:15] [INFO] ベースURL: http://127.0.0.1:8200/commander
[14:30:15] [INFO] テスト回数: 10回
[14:30:15] [INFO] ============================================================
[14:30:15] [INFO] [1/10] Connectivity Check 実行中...
[14:30:15] [INFO]   ✅ 成功: 3/3 minis available
...
[14:30:16] [INFO] ============================================================
[14:30:16] [INFO] ConnectivityCheck テスト完了: 成功=10, 失敗=0
[14:30:16] [INFO] ============================================================
```

## 注意事項

- Windows 環境（Python 3.13）前提で動作します
- 標準ライブラリのみを使用しています（`requests` は必要）
- テスト実行中は、Commander API と Hub API が起動している必要があります














